from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, StateGraph

from agents import SupportAgents
from database import (
    create_escalation,
    create_ticket,
    get_candidate_solutions,
    get_customer_history,
    get_management_report,
    get_similar_resolved_tickets,
    log_action,
    update_ticket,
)
from schemas import SupportState


class SupportCopilot:
    """
    Orchestrates the support ticket lifecycle using LangGraph.
    Handles intake, retrieval, decision-making, and resolution drafting.
    """
    def __init__(self):
        self.agents = SupportAgents()
        self.graph = self.build_graph()

    def intake(self, state: SupportState):
        """Node: Parses the incoming ticket and updates the database with initial classification."""
        parsed = self.agents.parse_ticket(state['customer_tier'], state['subject'], state['body'])
        update_ticket(state['ticket_id'], parsed.category, parsed.urgency, parsed.product_area, 'parsed')
        log_action(state['ticket_id'], 'parsed', 'parser', parsed.summary)
        return {
            'messages': [AIMessage(content=f'Parsed ticket as {parsed.category} / {parsed.urgency}.')],
            'parsed_ticket': parsed.model_dump(),
        }

    def retrieve(self, state: SupportState):
        """Node: Fetches candidate solutions, customer history, and similar cases from the database."""
        parsed = state['parsed_ticket']
        solutions = get_candidate_solutions(parsed['category'], state['subject'], state['body'])
        history = [item for item in get_customer_history(state['customer_name']) if item['id'] != state['ticket_id']]
        related_cases = [
            item for item in get_similar_resolved_tickets(parsed['category'], state['subject'], state['body'])
            if item['id'] != state['ticket_id']
        ]
        top_score = solutions[0]['score'] if solutions else 0
        log_action(
            state['ticket_id'],
            'retrieved_solutions',
            'retriever',
            f'Found {len(solutions)} candidate solutions. Top score={top_score}. Prior tickets={len(history)}. Similar cases={len(related_cases)}.',
        )
        return {
            'messages': [AIMessage(content=f'Retrieved {len(solutions)} candidate solutions, {len(history)} prior tickets, and {len(related_cases)} similar cases.')],
            'candidate_solutions': solutions,
            'customer_history': history,
            'related_cases': related_cases,
        }

    def decide(self, state: SupportState):
        """Node: Determines the next action (resolve, clarify, escalate) based on policy or LLM logic."""
        decision = self.agents.policy_decision(
            customer_tier=state['customer_tier'],
            parsed_ticket=state['parsed_ticket'],
            candidate_solutions=state['candidate_solutions'],
            customer_history=state['customer_history'],
            related_cases=state['related_cases'],
        )
        if decision is None:
            decision = self.agents.llm_decision(
                customer_tier=state['customer_tier'],
                parsed_ticket=state['parsed_ticket'],
                customer_history=state['customer_history'],
                related_cases=state['related_cases'],
                candidate_solutions=state['candidate_solutions'],
            )

        status = 'resolved' if decision['action'] == 'auto_resolve' else 'escalated' if decision['action'] == 'escalate' else 'needs_clarification'
        update_ticket(
            state['ticket_id'],
            state['parsed_ticket']['category'],
            state['parsed_ticket']['urgency'],
            state['parsed_ticket']['product_area'],
            status,
        )
        log_action(state['ticket_id'], 'decision', 'escalation_agent', f"{decision['action']}: {decision['rationale']}")
        if decision['action'] == 'escalate':
            create_escalation(state['ticket_id'], decision['rationale'], decision['assigned_team'])
        return {
            'messages': [AIMessage(content=f"Decision: {decision['action']}")],
            'decision': decision,
        }

    def write_resolution(self, state: SupportState):
        """Node: Drafts the final customer response and internal handoff documentation."""
        resolution = self.agents.draft_resolution(
            customer_name=state['customer_name'],
            customer_tier=state['customer_tier'],
            subject=state['subject'],
            body=state['body'],
            parsed_ticket=state['parsed_ticket'],
            customer_history=state['customer_history'],
            related_cases=state['related_cases'],
            candidate_solutions=state['candidate_solutions'],
            decision=state['decision'],
        )
        log_action(state['ticket_id'], 'drafted_resolution', 'writer', resolution.internal_note)
        if state['decision']['action'] == 'escalate':
            log_action(state['ticket_id'], 'handoff_packet_created', 'writer', resolution.handoff_packet[:500])
        return {
            'messages': [AIMessage(content='Resolution drafted.')],
            'resolution': resolution.model_dump(),
        }

    def build_graph(self):
        """Defines the LangGraph state machine structure."""
        graph_builder = StateGraph(SupportState)
        graph_builder.add_node('intake', self.intake)
        graph_builder.add_node('retrieve', self.retrieve)
        graph_builder.add_node('decide', self.decide)
        graph_builder.add_node('write', self.write_resolution)
        graph_builder.add_edge(START, 'intake')
        graph_builder.add_edge('intake', 'retrieve')
        graph_builder.add_edge('retrieve', 'decide')
        graph_builder.add_edge('decide', 'write')
        graph_builder.add_edge('write', END)
        return graph_builder.compile()

    def run_ticket(self, customer_name: str, customer_tier: str, subject: str, body: str):
        """Executes the full support workflow for a new ticket."""
        ticket_id = create_ticket(customer_name, customer_tier, subject, body)
        state: SupportState = {
            'messages': [HumanMessage(content=body)],
            'ticket_id': ticket_id,
            'customer_name': customer_name,
            'customer_tier': customer_tier,
            'subject': subject,
            'body': body,
            'parsed_ticket': {},
            'candidate_solutions': [],
            'customer_history': [],
            'related_cases': [],
            'decision': {},
            'resolution': {},
        }
        result = self.graph.invoke(state)
        return {
            'ticket_id': ticket_id,
            'parsed_ticket': result['parsed_ticket'],
            'candidate_solutions': result['candidate_solutions'],
            'customer_history': result['customer_history'],
            'related_cases': result['related_cases'],
            'decision': result['decision'],
            'resolution': result['resolution'],
            'management_report': get_management_report(),
        }
