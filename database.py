import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Dict, List

DB_PATH = Path(__file__).parent / 'support.db'


SEED_SOLUTIONS = [
    ('billing', 'Duplicate charge', 'We found duplicate billing on your account. Verify invoice IDs, refund the duplicate payment, and confirm the corrected balance to the customer.', 'billing,refund,payment,duplicate,invoice,charge', 'auto_resolve'),
    ('billing', 'Failed invoice payment', 'Ask the customer to retry with an updated payment method, verify card expiry, and share a secure billing portal link.', 'billing,invoice,payment,card,decline,portal', 'clarify'),
    ('access', 'Password reset issue', 'Confirm the account email, trigger a password reset, and verify whether the reset email was delivered.', 'access,password,login,reset,email', 'auto_resolve'),
    ('access', 'MFA lockout', 'Verify identity, issue a temporary MFA bypass if policy permits, and require re-enrollment after login.', 'access,mfa,login,lockout,authentication', 'escalate'),
    ('bug', '500 error on dashboard', 'Collect timestamp, affected page, user ID, and browser details. Check service logs and incident dashboard.', 'bug,500,dashboard,error,server', 'escalate'),
    ('bug', 'CSV export not working', 'Ask for the report name, browser, and error message. Try reproduction and provide workaround via manual export if available.', 'bug,export,csv,report,download', 'clarify'),
    ('bug', 'Mobile app crash on launch', 'Request device model, OS version, app version, and crash time. Route to mobile engineering if reproducible.', 'bug,mobile,crash,ios,android', 'escalate'),
    ('integration', 'Webhook delivery failure', 'Check webhook logs, retry delivery if safe, verify endpoint status code, and confirm signing secret configuration.', 'integration,webhook,api,retry,delivery', 'clarify'),
    ('integration', 'API authentication error', 'Verify API key scope, expiration, and environment mismatch between sandbox and production.', 'integration,api,auth,token,key,environment', 'clarify'),
    ('performance', 'Slow dashboard loading', 'Collect affected pages, time window, account size, and recent filtering behavior. Check known degradation notices.', 'performance,slow,dashboard,latency,loading', 'clarify'),
    ('performance', 'Search timing out', 'Confirm query, filters, and time range. Suggest narrowing results and escalate if timeout persists across accounts.', 'performance,search,timeout,latency,query', 'escalate'),
    ('security', 'Suspicious account activity', 'Immediately force password reset, review recent login IPs, and route to security operations.', 'security,breach,account,login,unauthorized,suspicious', 'escalate'),
    ('security', 'Possible data exposure concern', 'Acknowledge urgently, gather affected records and timeline, and escalate to security and legal review.', 'security,data,privacy,exposure,legal,records', 'escalate'),
    ('account', 'Need account ownership transfer', 'Collect current owner approval, target owner email, and organization details before completing transfer.', 'account,ownership,admin,transfer,approval', 'clarify'),
    ('account', 'User deprovisioning request', 'Verify admin authority, confirm user list, and process account removals while preserving audit logs.', 'account,admin,user-management,deprovisioning,offboarding', 'auto_resolve'),
]

STOPWORDS = {
    'the', 'and', 'for', 'with', 'from', 'this', 'that', 'your', 'have', 'has', 'been',
    'into', 'their', 'then', 'than', 'were', 'when', 'what', 'where', 'while', 'about',
    'after', 'before', 'cannot', 'could', 'would', 'should', 'there', 'here', 'team',
    'user', 'users', 'today', 'issue', 'ticket', 'customer', 'system', 'please', 'help',
}

SYNONYMS = {
    'csv': {'export', 'download', 'report'},
    'export': {'csv', 'download', 'report'},
    'login': {'signin', 'authentication', 'password', 'mfa'},
    'password': {'login', 'reset', 'authentication'},
    'billing': {'invoice', 'payment', 'refund', 'charge'},
    'api': {'webhook', 'integration', 'auth', 'token'},
    'timeout': {'slow', 'latency', 'performance'},
    'breach': {'security', 'unauthorized', 'privacy', 'exposure'},
    'dashboard': {'reporting', 'report', 'analytics'},
}



def tokenize(text: str) -> List[str]:
    """
    Converts text into a list of lowercase alphanumeric tokens, 
    filtering out short words and common stopwords.
    """
    return [token for token in re.findall(r'[a-z0-9]+', (text or '').lower()) if token not in STOPWORDS and len(token) > 2]



def expand_tokens(tokens: List[str]) -> List[str]:
    """
    Expands a list of tokens by adding predefined synonyms to improve retrieval recall.
    """
    expanded = set(tokens)
    for token in tokens:
        expanded.update(SYNONYMS.get(token, set()))
    return list(expanded)



def idf_for_documents(documents: List[List[str]]) -> Dict[str, float]:
    """
    Calculates Inverse Document Frequency (IDF) for a collection of tokenized documents.
    Used to weight the importance of terms in retrieval.
    """
    total_docs = max(len(documents), 1)
    df = Counter()
    for doc in documents:
        for token in set(doc):
            df[token] += 1
    return {token: math.log((1 + total_docs) / (1 + count)) + 1.0 for token, count in df.items()}



def weighted_overlap(query_tokens: List[str], doc_tokens: List[str], idf_map: Dict[str, float]) -> float:
    """
    Computes a similarity score between query tokens and document tokens using IDF weights.
    """
    if not query_tokens or not doc_tokens:
        return 0.0
    query_counter = Counter(query_tokens)
    doc_counter = Counter(doc_tokens)
    return sum(min(query_counter[token], doc_counter[token]) * idf_map.get(token, 1.0) for token in query_counter if token in doc_counter)



def get_connection():
    """Returns a standard sqlite3 connection to the support database."""
    return sqlite3.connect(DB_PATH)



def init_db():
    """Initializes the database schema if tables do not already exist."""
    with get_connection() as conn:
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT,
                customer_tier TEXT,
                subject TEXT,
                body TEXT,
                category TEXT,
                urgency TEXT,
                product_area TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS solutions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                tags TEXT,
                resolution_type TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS ticket_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER,
                action_type TEXT,
                actor TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS escalations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER,
                escalation_reason TEXT,
                assigned_team TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )



def seed_solutions():
    """Populates the solutions table with initial seed data if it is empty."""
    with get_connection() as conn:
        count = conn.execute('SELECT COUNT(*) FROM solutions').fetchone()[0]
        if count:
            return
        conn.executemany(
            'INSERT INTO solutions (category, title, content, tags, resolution_type) VALUES (?, ?, ?, ?, ?)',
            SEED_SOLUTIONS,
        )



def create_ticket(customer_name: str, customer_tier: str, subject: str, body: str) -> int:
    """Inserts a new support ticket into the database and returns its ID."""
    with get_connection() as conn:
        cur = conn.execute(
            'INSERT INTO tickets (customer_name, customer_tier, subject, body, status) VALUES (?, ?, ?, ?, ?)',
            (customer_name, customer_tier, subject, body, 'new'),
        )
        return int(cur.lastrowid)



def update_ticket(ticket_id: int, category: str, urgency: str, product_area: str, status: str):
    """Updates the classification and status of an existing ticket."""
    with get_connection() as conn:
        conn.execute(
            'UPDATE tickets SET category = ?, urgency = ?, product_area = ?, status = ? WHERE id = ?',
            (category, urgency, product_area, status, ticket_id),
        )



def log_action(ticket_id: int, action_type: str, actor: str, notes: str):
    """Logs an audit trail entry for actions taken on a specific ticket."""
    with get_connection() as conn:
        conn.execute(
            'INSERT INTO ticket_actions (ticket_id, action_type, actor, notes) VALUES (?, ?, ?, ?)',
            (ticket_id, action_type, actor, notes),
        )



def create_escalation(ticket_id: int, escalation_reason: str, assigned_team: str, status: str = 'open'):
    """Records an escalation event for a ticket, assigning it to a specific team."""
    with get_connection() as conn:
        conn.execute(
            'INSERT INTO escalations (ticket_id, escalation_reason, assigned_team, status) VALUES (?, ?, ?, ?)',
            (ticket_id, escalation_reason, assigned_team, status),
        )



def get_customer_history(customer_name: str, limit: int = 5) -> List[Dict]:
    """Retrieves the most recent tickets submitted by a specific customer."""
    with get_connection() as conn:
        rows = conn.execute(
            '''
            SELECT id, subject, category, urgency, status, created_at
            FROM tickets
            WHERE customer_name = ?
            ORDER BY id DESC
            LIMIT ?
            ''',
            (customer_name, limit),
        ).fetchall()
    return [
        {
            'id': row[0],
            'subject': row[1],
            'category': row[2],
            'urgency': row[3],
            'status': row[4],
            'created_at': row[5],
        }
        for row in rows
    ]



def get_candidate_solutions(category: str, subject: str, body: str, limit: int = 5) -> List[Dict]:
    """
    Performs a weighted lexical search to find the most relevant 
    predefined solutions for a given ticket.
    """
    base_query_tokens = tokenize(' '.join([subject, body, category]))
    query_tokens = expand_tokens(base_query_tokens)

    with get_connection() as conn:
        rows = conn.execute('SELECT id, category, title, content, tags, resolution_type FROM solutions').fetchall()

    documents = [expand_tokens(tokenize(' '.join([row[1], row[2], row[3], row[4] or '']))) for row in rows]
    idf_map = idf_for_documents(documents)

    ranked = []
    for row, _doc_tokens in zip(rows, documents):
        title_tokens = expand_tokens(tokenize(row[2]))
        tag_tokens = expand_tokens(tokenize((row[4] or '').replace(',', ' ')))
        content_tokens = expand_tokens(tokenize(row[3]))

        score = 0.0
        score += weighted_overlap(query_tokens, title_tokens, idf_map) * 1.8
        score += weighted_overlap(query_tokens, tag_tokens, idf_map) * 1.5
        score += weighted_overlap(query_tokens, content_tokens, idf_map)
        if row[1] == category:
            score += 4.0
        if any(token in title_tokens for token in base_query_tokens):
            score += 1.2
        ranked.append(
            {
                'id': row[0],
                'category': row[1],
                'title': row[2],
                'content': row[3],
                'tags': row[4],
                'resolution_type': row[5],
                'score': round(score, 2),
            }
        )

    ranked.sort(key=lambda item: (item['score'], item['category'] == category, item['id']), reverse=True)
    return ranked[:limit]



def get_similar_resolved_tickets(category: str, subject: str, body: str, limit: int = 3) -> List[Dict]:
    """
    Searches historical tickets for similar resolved or escalated cases 
    to provide context for the current decision.
    """
    base_query_tokens = tokenize(' '.join([subject, body, category]))
    query_tokens = expand_tokens(base_query_tokens)

    with get_connection() as conn:
        rows = conn.execute(
            '''
            SELECT id, customer_name, subject, body, category, urgency, status, created_at
            FROM tickets
            WHERE status IN ('resolved', 'escalated', 'needs_clarification')
            ORDER BY id DESC
            LIMIT 100
            '''
        ).fetchall()

    if not rows:
        return []

    documents = [expand_tokens(tokenize(' '.join([row[2], row[3], row[4] or '']))) for row in rows]
    idf_map = idf_for_documents(documents)

    ranked = []
    for row, doc_tokens in zip(rows, documents):
        lexical_overlap = weighted_overlap(query_tokens, doc_tokens, idf_map)
        overlap_tokens = set(query_tokens).intersection(set(doc_tokens))
        meaningful_overlap = [token for token in overlap_tokens if token != category]
        if not meaningful_overlap:
            continue

        score = lexical_overlap
        if row[4] == category:
            score += 3.0
        if score < 6.0:
            continue

        ranked.append(
            {
                'id': row[0],
                'customer_name': row[1],
                'subject': row[2],
                'category': row[4],
                'urgency': row[5],
                'status': row[6],
                'created_at': row[7],
                'score': round(score, 2),
            }
        )

    ranked.sort(key=lambda item: (item['score'], item['id']), reverse=True)
    return ranked[:limit]



def get_management_report() -> Dict:
    """
    Generates an aggregate report of support metrics, including 
    resolution rates, urgency breakdowns, and recent activity.
    """
    with get_connection() as conn:
        total_tickets = conn.execute('SELECT COUNT(*) FROM tickets').fetchone()[0]
        open_escalations = conn.execute("SELECT COUNT(*) FROM escalations WHERE status = 'open'").fetchone()[0]
        auto_resolved = conn.execute("SELECT COUNT(*) FROM tickets WHERE status = 'resolved'").fetchone()[0]
        needs_clarification = conn.execute("SELECT COUNT(*) FROM tickets WHERE status = 'needs_clarification'").fetchone()[0]
        category_rows = conn.execute(
            'SELECT COALESCE(category, "unclassified"), COUNT(*) FROM tickets GROUP BY COALESCE(category, "unclassified") ORDER BY COUNT(*) DESC LIMIT 5'
        ).fetchall()
        urgency_rows = conn.execute(
            'SELECT COALESCE(urgency, "unknown"), COUNT(*) FROM tickets GROUP BY COALESCE(urgency, "unknown") ORDER BY COUNT(*) DESC'
        ).fetchall()
        recent_rows = conn.execute(
            '''
            SELECT id, customer_name, subject, status, urgency, created_at
            FROM tickets
            ORDER BY id DESC
            LIMIT 10
            '''
        ).fetchall()
        team_rows = conn.execute(
            'SELECT assigned_team, COUNT(*) FROM escalations GROUP BY assigned_team ORDER BY COUNT(*) DESC'
        ).fetchall()

    def pct(value: int, total: int) -> float:
        return round((value / total) * 100, 1) if total else 0.0

    return {
        'totals': {
            'tickets': total_tickets,
            'open_escalations': open_escalations,
            'auto_resolved': auto_resolved,
            'needs_clarification': needs_clarification,
            'auto_resolution_rate_pct': pct(auto_resolved, total_tickets),
        },
        'top_categories': [{'category': row[0], 'count': row[1]} for row in category_rows],
        'urgency_breakdown': [{'urgency': row[0], 'count': row[1]} for row in urgency_rows],
        'escalation_teams': [{'team': row[0], 'count': row[1]} for row in team_rows],
        'recent_tickets': [
            {
                'id': row[0],
                'customer_name': row[1],
                'subject': row[2],
                'status': row[3],
                'urgency': row[4],
                'created_at': row[5],
            }
            for row in recent_rows
        ],
    }
