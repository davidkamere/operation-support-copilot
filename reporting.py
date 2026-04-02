import json
from typing import Dict, List, Tuple


STATUS_STYLES = {
    'auto_resolve': {'label': 'Auto-resolve', 'bg': '#e6f7ec', 'border': '#2e7d32', 'text': '#1b5e20'},
    'clarify': {'label': 'Clarify', 'bg': '#fff7e6', 'border': '#f9a825', 'text': '#8d6e00'},
    'escalate': {'label': 'Escalate', 'bg': '#fdecea', 'border': '#c62828', 'text': '#8e0000'},
}



def render_dashboard(report: Dict) -> str:
    """Renders the management report as a Markdown string for the dashboard."""
    totals = report['totals']
    lines = [
        '## Ops Dashboard',
        f"- Total tickets: **{totals['tickets']}**",
        f"- Open escalations: **{totals['open_escalations']}**",
        f"- Auto-resolved: **{totals['auto_resolved']}** ({totals['auto_resolution_rate_pct']}%)",
        f"- Needs clarification: **{totals['needs_clarification']}**",
        '',
        '### Top Categories',
    ]
    lines.extend([f"- {item['category']}: {item['count']}" for item in report['top_categories']] or ['- None yet'])
    lines.append('')
    lines.append('### Urgency Breakdown')
    lines.extend([f"- {item['urgency']}: {item['count']}" for item in report['urgency_breakdown']] or ['- None yet'])
    lines.append('')
    lines.append('### Escalation Teams')
    lines.extend([f"- {item['team']}: {item['count']}" for item in report['escalation_teams']] or ['- None yet'])
    return '\n'.join(lines)



def render_recent_tickets(report: Dict) -> str:
    """Formats the list of recent tickets as a JSON string."""
    return json.dumps(report['recent_tickets'], indent=2)



def render_kpi_cards(report: Dict) -> str:
    """Generates HTML cards for key performance indicators."""
    totals = report['totals']
    cards = [
        ('Total Tickets', totals['tickets']),
        ('Open Escalations', totals['open_escalations']),
        ('Auto-resolution Rate', f"{totals['auto_resolution_rate_pct']}%"),
        ('Needs Clarification', totals['needs_clarification']),
    ]
    html_cards = []
    for title, value in cards:
        html_cards.append(
            f"""
            <div style='flex:1; min-width:160px; background:#ffffff; border:1px solid #d8dee9; border-radius:16px; padding:16px 18px; box-shadow:0 1px 2px rgba(16,24,40,0.06);'>
              <div style='font-size:12px; text-transform:uppercase; letter-spacing:0.06em; color:#5f6b7a; margin-bottom:8px;'>{title}</div>
              <div style='font-size:28px; font-weight:700; color:#132238;'>{value}</div>
            </div>
            """
        )
    return "<div style='display:flex; gap:12px; flex-wrap:wrap; margin:8px 0 12px 0;'>" + ''.join(html_cards) + '</div>'



def render_decision_banner(decision: Dict) -> str:
    """Generates a styled HTML banner displaying the copilot's decision."""
    action = decision.get('action', 'clarify')
    style = STATUS_STYLES.get(action, STATUS_STYLES['clarify'])
    return f"""
    <div style='background:{style['bg']}; border:2px solid {style['border']}; border-radius:18px; padding:18px 20px; margin:8px 0 14px 0;'>
      <div style='font-size:12px; text-transform:uppercase; letter-spacing:0.08em; color:{style['text']}; font-weight:700; margin-bottom:8px;'>Decision</div>
      <div style='font-size:28px; font-weight:800; color:{style['text']}; margin-bottom:10px;'>{style['label']}</div>
      <div style='font-size:15px; color:#243447; margin-bottom:6px;'><strong>Why:</strong> {decision.get('rationale', 'No rationale provided.')}</div>
      <div style='font-size:14px; color:#425466;'><strong>SLA policy:</strong> {decision.get('sla_policy_applied', 'n/a')} &nbsp; | &nbsp; <strong>Assigned team:</strong> {decision.get('assigned_team', 'support')} &nbsp; | &nbsp; <strong>Confidence:</strong> {decision.get('confidence', 'n/a')}</div>
    </div>
    """



def render_parsed_summary(parsed_ticket: Dict) -> str:
    """Generates an HTML summary of the parsed ticket metadata."""
    missing = parsed_ticket.get('missing_information') or []
    missing_text = ''.join([f"<li>{item}</li>" for item in missing]) if missing else '<li>No missing information detected.</li>'
    return f"""
    <div style='background:#ffffff; border:1px solid #d8dee9; border-radius:16px; padding:16px 18px;'>
      <div style='font-size:12px; text-transform:uppercase; letter-spacing:0.06em; color:#5f6b7a; margin-bottom:8px;'>Parsed Summary</div>
      <div style='font-size:20px; font-weight:700; color:#132238; margin-bottom:10px;'>{parsed_ticket.get('summary', 'No summary')}</div>
      <div style='font-size:14px; color:#243447; margin-bottom:6px;'><strong>Category:</strong> {parsed_ticket.get('category', 'n/a')}</div>
      <div style='font-size:14px; color:#243447; margin-bottom:6px;'><strong>Urgency:</strong> {parsed_ticket.get('urgency', 'n/a')}</div>
      <div style='font-size:14px; color:#243447; margin-bottom:10px;'><strong>Product area:</strong> {parsed_ticket.get('product_area', 'n/a')}</div>
      <div style='font-size:13px; color:#425466;'><strong>Missing information</strong></div>
      <ul style='margin-top:8px; padding-left:18px; color:#425466;'>{missing_text}</ul>
    </div>
    """



def render_top_solution(candidate_solutions: List[Dict]) -> str:
    """Generates an HTML block for the highest-ranked candidate solution."""
    if not candidate_solutions:
        return "<div style='background:#ffffff; border:1px solid #d8dee9; border-radius:16px; padding:16px 18px;'>No solution candidates found.</div>"
    top = candidate_solutions[0]
    return f"""
    <div style='background:#ffffff; border:1px solid #d8dee9; border-radius:16px; padding:16px 18px;'>
      <div style='font-size:12px; text-transform:uppercase; letter-spacing:0.06em; color:#5f6b7a; margin-bottom:8px;'>Top Ranked Solution</div>
      <div style='font-size:20px; font-weight:700; color:#132238; margin-bottom:8px;'>{top.get('title', 'Untitled')}</div>
      <div style='font-size:14px; color:#243447; margin-bottom:6px;'><strong>Category:</strong> {top.get('category', 'n/a')} &nbsp; | &nbsp; <strong>Resolution type:</strong> {top.get('resolution_type', 'n/a')} &nbsp; | &nbsp; <strong>Score:</strong> {top.get('score', 'n/a')}</div>
      <div style='font-size:14px; color:#425466;'>{top.get('content', '')}</div>
    </div>
    """



def render_handoff_packet(decision: Dict, handoff_packet: str) -> str:
    """Generates a styled HTML block for the human handoff documentation."""
    action = decision.get('action')
    style = STATUS_STYLES.get(action or 'clarify', STATUS_STYLES['clarify'])
    border = style['border'] if action == 'escalate' else '#d8dee9'
    bg = '#fff8f7' if action == 'escalate' else '#ffffff'
    title = 'Escalation Handoff Packet' if action == 'escalate' else 'Handoff Status'
    return f"""
    <div style='background:{bg}; border:2px solid {border}; border-radius:18px; padding:18px 20px; margin:6px 0 12px 0;'>
      <div style='font-size:12px; text-transform:uppercase; letter-spacing:0.08em; color:#5f6b7a; font-weight:700; margin-bottom:10px;'>{title}</div>
      <div style='font-size:14px; color:#243447; white-space:pre-wrap; line-height:1.5;'>{handoff_packet}</div>
    </div>
    """



def solution_rows(candidate_solutions: List[Dict]) -> List[List]:
    """Formats candidate solutions for display in a Gradio Dataframe."""
    return [
        [item.get('title', ''), item.get('category', ''), item.get('resolution_type', ''), item.get('score', '')]
        for item in candidate_solutions
    ]



def similar_case_rows(related_cases: List[Dict]) -> List[List]:
    """Formats similar historical cases for display in a Gradio Dataframe."""
    return [
        [item.get('subject', ''), item.get('status', ''), item.get('urgency', ''), item.get('score', '')]
        for item in related_cases
    ]
