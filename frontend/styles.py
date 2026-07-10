"""All CSS lives here. Import CUSTOM_CSS and st.markdown it once in app.py."""

CUSTOM_CSS = """
<style>
.main .block-container {
    padding: 1.5rem 2.5rem 2rem 2.5rem !important;
    max-width: 1200px;
    margin: 0 auto;
}
.title {
    font-size: 3.2rem;
    font-weight: 800;
    background: linear-gradient(135deg, #1a1a2e, #4f8bfa, #1a1a2e);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    text-align: center;
    margin-bottom: 0.2rem;
    letter-spacing: -0.02em;
}
.tagline {
    text-align: center;
    font-size: 1.2rem;
    font-weight: 300;
    color: #4a5568;
    margin-top: -0.2rem;
    margin-bottom: 1.2rem;
    font-style: italic;
}
.howto {
    text-align: center;
    font-size: 0.95rem;
    color: #6c757d;
    margin-bottom: 1.5rem;
    line-height: 1.6;
    border-bottom: 1px solid #e9ecef;
    padding-bottom: 0.8rem;
}
.assistant-msg {
    background: #e9f0ff;
    border-radius: 12px 12px 12px 4px;
    padding: 12px 16px;
    margin: 8px 0;
    font-size: 0.95rem;
    line-height: 1.5;
    color: #1a1a2e;
}
.user-msg {
    background: #e9ecef;
    border-radius: 12px 12px 4px 12px;
    padding: 12px 16px;
    margin: 8px 0;
    font-size: 0.95rem;
    text-align: right;
    color: #1a1a2e;
}
.route-card {
    background: white;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 6px 0;
    border: 1px solid #e9ecef;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
.route-card .label {
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #6c757d;
}
.route-card .value {
    font-size: 1.1rem;
    font-weight: 500;
    color: #1a1a2e;
}
</style>
"""
