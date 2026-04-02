import gradio as gr

from copilot import SupportCopilot
from database import get_management_report, init_db, seed_solutions
from reporting import (
    render_dashboard,
    render_decision_banner,
    render_handoff_packet,
    render_kpi_cards,
    render_parsed_summary,
    render_recent_tickets,
    render_top_solution,
    similar_case_rows,
    solution_rows,
)

init_db()
seed_solutions()
copilot = SupportCopilot()



def process_ticket(customer_name: str, customer_tier: str, subject: str, body: str):
    result = copilot.run_ticket(customer_name, customer_tier, subject, body)
    resolution = result['resolution']
    report = result['management_report']
    return (
        f"Ticket #{result['ticket_id']}",
        render_decision_banner(result['decision']),
        render_parsed_summary(result['parsed_ticket']),
        render_top_solution(result['candidate_solutions']),
        resolution['customer_reply'],
        resolution['internal_note'],
        render_handoff_packet(result['decision'], resolution['handoff_packet']),
        resolution['management_summary'],
        solution_rows(result['candidate_solutions']),
        similar_case_rows(result['related_cases']),
        result['customer_history'],
        result['parsed_ticket'],
        result['decision'],
        result['candidate_solutions'],
        result['related_cases'],
        render_kpi_cards(report),
        render_dashboard(report),
        render_recent_tickets(report),
    )



def refresh_dashboard():
    report = get_management_report()
    return render_kpi_cards(report), render_dashboard(report), render_recent_tickets(report)


css = """
.gradio-container {
  background: linear-gradient(180deg, #f5f7fb 0%, #eef3f9 100%);
}
.block-title h1, .block-title h2, .block-title h3 {
  letter-spacing: -0.02em;
}
"""


with gr.Blocks(title='Operation Support System', theme=gr.themes.Soft(primary_hue='blue', neutral_hue='slate'), css=css) as ui:
    gr.Markdown('## Customer Escalation & Resolution Copilot')
    gr.Markdown('A support operations console for triage, retrieval, escalation decisions, human handoff, and management visibility.')

    with gr.Row():
        customer_name = gr.Textbox(label='Customer Name', value='Alex Morgan')
        customer_tier = gr.Dropdown(['standard', 'priority', 'enterprise'], value='priority', label='Customer Tier')

    subject = gr.Textbox(label='Subject', value='CSV export fails for finance dashboard')
    body = gr.Textbox(
        label='Ticket Body',
        lines=8,
        value="Our finance team cannot export CSV reports from the dashboard. The export button spins and then fails with no file downloaded. This is affecting today's reporting deadline.",
    )

    with gr.Row():
        run_button = gr.Button('Process Ticket', variant='primary')
        refresh_button = gr.Button('Refresh Ops Dashboard')

    ticket_id = gr.Textbox(label='Ticket ID')
    decision_banner = gr.HTML(label='Decision Summary')

    with gr.Tabs():
        with gr.Tab('Ticket Review'):
            parsed_summary = gr.HTML(label='Parsed Summary')
            top_solution = gr.HTML(label='Top Solution')
            customer_reply = gr.Markdown(label='Customer Reply')
            internal_note = gr.Markdown(label='Internal Note')

        with gr.Tab('Context'):
            ranked_solutions = gr.Dataframe(
                headers=['Title', 'Category', 'Resolution Type', 'Score'],
                datatype=['str', 'str', 'str', 'number'],
                row_count=(5, 'dynamic'),
                col_count=(4, 'fixed'),
                label='Ranked Solutions',
                interactive=False,
            )
            similar_cases = gr.Dataframe(
                headers=['Subject', 'Status', 'Urgency', 'Score'],
                datatype=['str', 'str', 'str', 'number'],
                row_count=(5, 'dynamic'),
                col_count=(4, 'fixed'),
                label='Similar Resolved Cases',
                interactive=False,
            )
            customer_history = gr.JSON(label='Customer History')

        with gr.Tab('Handoff'):
            handoff_packet = gr.HTML(label='Human Handoff Packet')
            management_summary = gr.Markdown(label='Management Summary')

        with gr.Tab('Ops Dashboard'):
            kpi_cards = gr.HTML(label='KPI Cards', value=render_kpi_cards(get_management_report()))
            dashboard = gr.Markdown(label='Ops Dashboard', value=render_dashboard(get_management_report()))
            recent_tickets = gr.Code(label='Recent Tickets', language='json', value=render_recent_tickets(get_management_report()))

        with gr.Tab('Debug Details'):
            parsed_ticket = gr.JSON(label='Parsed Ticket JSON')
            decision = gr.JSON(label='Escalation Decision JSON')
            candidate_solutions = gr.JSON(label='Candidate Solutions JSON')
            related_cases = gr.JSON(label='Related Cases JSON')

    run_button.click(
        process_ticket,
        inputs=[customer_name, customer_tier, subject, body],
        outputs=[
            ticket_id,
            decision_banner,
            parsed_summary,
            top_solution,
            customer_reply,
            internal_note,
            handoff_packet,
            management_summary,
            ranked_solutions,
            similar_cases,
            customer_history,
            parsed_ticket,
            decision,
            candidate_solutions,
            related_cases,
            kpi_cards,
            dashboard,
            recent_tickets,
        ],
    )

    refresh_button.click(refresh_dashboard, outputs=[kpi_cards, dashboard, recent_tickets])

ui.launch(inbrowser=True)
