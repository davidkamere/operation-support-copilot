from typing import Annotated, Any, Dict, List

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class TicketParse(BaseModel):
    """Structured output from the ticket parsing agent."""
    category: str = Field(description='Ticket category such as billing, access, bug, integration, performance, security, or account.')
    urgency: str = Field(description='Urgency level: low, medium, high, or critical.')
    product_area: str = Field(description='Product or operational area affected.')
    summary: str = Field(description='Short summary of the issue.')
    missing_information: List[str] = Field(description='Any key information that is missing.')


class EscalationDecision(BaseModel):
    """Structured output from the decision-making agent."""
    action: str = Field(description='One of auto_resolve, clarify, or escalate.')
    rationale: str = Field(description='Reason for the decision.')
    assigned_team: str = Field(description='Team to assign if escalation is needed, otherwise support.')
    confidence: str = Field(description='Decision confidence: low, medium, or high.')
    sla_policy_applied: str = Field(description='The SLA or support policy applied to the decision.')


class ResolutionDraft(BaseModel):
    """Structured output from the resolution drafting agent."""
    customer_reply: str = Field(description='Draft response to the customer.')
    internal_note: str = Field(description='Internal support note or handoff summary.')
    management_summary: str = Field(description='Short management-facing summary of the case and decision.')
    handoff_packet: str = Field(description='Structured escalation packet for the next human support team. Use markdown. If no escalation is needed, say so clearly.')


class SupportState(TypedDict):
    """The shared state object used by LangGraph to track ticket progress."""
    messages: Annotated[List[Any], add_messages]
    ticket_id: int
    customer_name: str
    customer_tier: str
    subject: str
    body: str
    parsed_ticket: Dict
    candidate_solutions: List[Dict]
    customer_history: List[Dict]
    related_cases: List[Dict]
    decision: Dict
    resolution: Dict
