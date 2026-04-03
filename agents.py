import json
from typing import Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from config import make_llm
from schemas import EscalationDecision, ResolutionDraft, TicketParse


class SupportAgents:
    """
    A collection of LLM-powered agents responsible for parsing tickets,
    making escalation decisions based on policy, and drafting resolutions.
    """
    def __init__(self):
        self.parser_llm = make_llm().with_structured_output(TicketParse)
        self.decision_llm = make_llm().with_structured_output(EscalationDecision)
        self.writer_llm = make_llm().with_structured_output(ResolutionDraft)

    def parse_ticket(self, customer_tier: str, subject: str, body: str) -> TicketParse:
        """Uses LLM to extract structured metadata and a summary from the raw ticket text."""
        system = SystemMessage(
            content=(
                'You parse support tickets for high-volume operations teams. '
                'Classify issue type, urgency, product area, summarize the issue, and note missing information. '
                'Use critical urgency for security incidents, outages, severe data risk, or urgent business-blocking failures.'
            )
        )
        user = HumanMessage(content=f'Customer tier: {customer_tier}\nSubject: {subject}\nBody: {body}')
        return self.parser_llm.invoke([system, user])

    def team_for(self, category: str, customer_tier: str) -> str:
        """Maps ticket categories and customer tiers to the appropriate internal support team."""
        if category == 'security':
            return 'security_ops'
        if customer_tier == 'enterprise':
            return 'enterprise_support'
        if category in {'bug', 'performance'}:
            return 'engineering_support'
        if category == 'billing':
            return 'billing_ops'
        if category == 'integration':
            return 'developer_support'
        return 'support'

    def policy_decision(
        self,
        customer_tier: str,
        parsed_ticket: Dict,
        candidate_solutions: List[Dict],
        customer_history: List[Dict],
        related_cases: List[Dict],
    ) -> Optional[Dict]:
        """
        Applies deterministic business rules to decide on escalation or resolution 
        before falling back to LLM reasoning.
        """
        urgency = parsed_ticket['urgency']
        category = parsed_ticket['category']
        missing = parsed_ticket.get('missing_information', [])
        top_solution = candidate_solutions[0] if candidate_solutions else None
        top_score = top_solution['score'] if top_solution else 0
        repeat_high_risk = sum(
            1 for item in customer_history if item.get('category') == category and item.get('status') in {'escalated', 'needs_clarification'}
        ) >= 2

        if category == 'security' or urgency == 'critical':
            return {
                'action': 'escalate',
                'rationale': 'Security or critical incidents bypass normal triage and require immediate human intervention.',
                'assigned_team': self.team_for(category, customer_tier),
                'confidence': 'high',
                'sla_policy_applied': 'critical_incident_policy',
            }

        if customer_tier == 'enterprise' and urgency in {'high', 'critical'}:
            return {
                'action': 'escalate',
                'rationale': 'Enterprise high-severity cases must route to human support under SLA policy.',
                'assigned_team': 'enterprise_support',
                'confidence': 'high',
                'sla_policy_applied': 'enterprise_high_severity_policy',
            }

        if repeat_high_risk and urgency in {'medium', 'high'}:
            return {
                'action': 'escalate',
                'rationale': 'This customer has repeated unresolved tickets in the same area, so manual intervention is warranted.',
                'assigned_team': self.team_for(category, customer_tier),
                'confidence': 'high',
                'sla_policy_applied': 'repeat_failure_policy',
            }

        if missing and urgency in {'low', 'medium'}:
            return {
                'action': 'clarify',
                'rationale': 'Key information is missing, and the case can be handled faster by collecting details before escalation.',
                'assigned_team': 'support',
                'confidence': 'high',
                'sla_policy_applied': 'missing_information_policy',
            }

        if top_solution and top_solution['resolution_type'] == 'auto_resolve' and top_score >= 8 and urgency in {'low', 'medium'}:
            return {
                'action': 'auto_resolve',
                'rationale': 'A strong low-risk known solution was found, so the case can be resolved automatically.',
                'assigned_team': 'support',
                'confidence': 'high',
                'sla_policy_applied': 'known_solution_policy',
            }

        if related_cases and top_solution and top_score >= 7 and urgency == 'medium' and top_solution['resolution_type'] != 'escalate':
            return {
                'action': 'clarify',
                'rationale': 'There are similar prior cases, but the pattern still points to collecting one more round of specifics before auto-resolution.',
                'assigned_team': 'support',
                'confidence': 'medium',
                'sla_policy_applied': 'similar_case_review_policy',
            }

        return None

    def llm_decision(
        self,
        customer_tier: str,
        parsed_ticket: Dict,
        customer_history: List[Dict],
        related_cases: List[Dict],
        candidate_solutions: List[Dict],
    ) -> Dict:
        """Uses LLM reasoning to make a decision when business rules do not provide a clear path."""
        system = SystemMessage(
            content=(
                'You are an escalation decision agent for customer support. '
                'Use the customer tier, urgency, prior ticket history, similar resolved cases, and ranked candidate solutions. '
                'Choose auto_resolve when a known solution is strong and low-risk, '
                'clarify when information is missing, and escalate when urgency is high, risk is high, or confidence is low. '
                'If enterprise impact is material, bias toward escalation.'
            )
        )
        user = HumanMessage(
            content=(
                f'Customer tier: {customer_tier}\n'
                f'Parsed ticket: {json.dumps(parsed_ticket, indent=2)}\n'
                f'Customer history: {json.dumps(customer_history, indent=2)}\n'
                f'Similar resolved cases: {json.dumps(related_cases, indent=2)}\n'
                f'Candidate solutions: {json.dumps(candidate_solutions, indent=2)}'
            )
        )
        return self.decision_llm.invoke([system, user]).model_dump()

    def draft_resolution(
        self,
        customer_name: str,
        customer_tier: str,
        subject: str,
        body: str,
        parsed_ticket: Dict,
        customer_history: List[Dict],
        related_cases: List[Dict],
        candidate_solutions: List[Dict],
        decision: Dict,
    ) -> ResolutionDraft:
        """Generates tailored responses for the customer, internal notes, and management summaries."""
        system = SystemMessage(
            content=(
                'You write support outputs for three audiences: the customer, the internal support team, and management. '
                'Be concise, professional, and consistent with the escalation decision. '
                'If the action is clarify, ask directly for the missing information. '
                'If the action is escalate, explain next steps and expected human follow-up. '
                'Always include a human handoff packet. For escalations, make it a concise markdown brief with these sections: Escalation reason, Customer impact, What we know, Missing information, Candidate fixes checked, Similar past cases, Recommended next steps, Assigned team. '
                'If the action is not escalate, say that no human handoff is required and why.'
            )
        )
        user = HumanMessage(
            content=(
                f'Customer name: {customer_name}\n'
                f'Customer tier: {customer_tier}\n'
                f'Ticket subject: {subject}\n'
                f'Ticket body: {body}\n'
                f'Parsed ticket: {json.dumps(parsed_ticket, indent=2)}\n'
                f'Customer history: {json.dumps(customer_history, indent=2)}\n'
                f'Similar resolved cases: {json.dumps(related_cases, indent=2)}\n'
                f'Candidate solutions: {json.dumps(candidate_solutions, indent=2)}\n'
                f'Decision: {json.dumps(decision, indent=2)}'
            )
        )
        return self.writer_llm.invoke([system, user])
