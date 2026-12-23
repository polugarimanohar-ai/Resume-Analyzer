# AI Resume Analyzer

An AI-assisted resume and job-description analyzer built with Streamlit, n8n, and the Groq API. Upload a PDF resume, provide a job description, and receive a role-specific analysis and rewritten resume.

## Screenshots

### Resume Analyzer

![AI Resume Analyzer interface](assets/resume-analyzer-ui.png)

### n8n Analysis Workflow

![Resume analysis n8n workflow](assets/n8n-workflow.png)

## Features

- Upload a resume as a PDF and compare it with a job description.
- Review an AI-estimated match score and separate skill, experience, education, project, and keyword scores.
- Explore matching and missing skills, experience and education analysis, project feedback, strengths, weaknesses, and suggestions.
- Generate and edit a rewritten, ATS-friendly resume before downloading it as a text file.
- Download a PDF report containing the analysis.

The match score is an AI estimate, not an official ATS score. Review the analysis and rewritten resume carefully before using them.

## How It Works

1. The Streamlit app sends the resume PDF, email address, and job description to an n8n webhook.
2. The workflow extracts text from the PDF and sends the resume and job description to Groq for analysis.
3. If the uploaded document is a resume, the workflow requests a role-targeted rewrite and returns structured results to the app.
4. The app displays the results and lets you download the analysis report and edited resume.

## Requirements

- Python 3.10 or newer
- An n8n instance
- A Groq API key configured as an n8n credential

## Setup

### 1. Clone the repository and install dependencies

```powershell
git clone https://github.com/polugarimanohar-ai/Resume-Analyzer.git
cd Resume-Analyzer

py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Import and configure the n8n workflow

1. In n8n, import `Resume_Analyser.json`.
2. Configure valid Groq API credentials for both Groq HTTP Request nodes.
3. Activate the workflow.
4. Copy the workflow's **Production URL** for the `resume-analyzer` webhook.

The workflow calls Groq twice: once to analyze the resume and job description, and again to produce the rewritten resume.

### 3. Configure the webhook URL and run the app

For a local n8n instance using the default webhook path:

```powershell
$env:N8N_WEBHOOK_URL = "http://localhost:5678/webhook/resume-analyzer"
streamlit run app.py
```

If n8n is hosted elsewhere, set `N8N_WEBHOOK_URL` to the active workflow's production webhook URL instead. Configure this environment variable in your hosting provider when deploying the Streamlit app; do not use `localhost` for a separately hosted n8n service.

Open the local Streamlit URL printed in the terminal (usually `http://localhost:8501`).

## GitHub Pages preview

The static resume analyzer is available from the repository root at `index.html` and is published through GitHub Pages. It provides a frontend preview only until a production n8n webhook is configured.

To enable resume analysis, set `WEBHOOK_URL` in `resume-analyzer.html` to the active workflow's public HTTPS production URL. Do not use `localhost` in a public site. GitHub Pages only hosts static files; it does not run the Streamlit app or n8n workflow.

## Project Files

| Path | Description |
|---|---|
| `app.py` | Streamlit user interface, response handling, and report downloads |
| `Resume_Analyser.json` | Importable n8n workflow |
| `requirements.txt` | Python dependencies |
| `assets/` | README screenshots |

## Privacy

The uploaded resume PDF, email address, and job description are sent to the n8n webhook configured by `N8N_WEBHOOK_URL`. The workflow sends the extracted resume text, email address, and job description to Groq for processing. Only use documents and personal information you have permission to process, and review the privacy and data-retention policies of your n8n host and AI provider.

## Troubleshooting

- **Cannot connect to n8n:** Confirm `N8N_WEBHOOK_URL` is correct and the workflow is active. For local testing, n8n must be running on the same computer.
- **Webhook returns an error:** Check the n8n execution log and confirm both Groq nodes have working credentials.
- **Resume text cannot be extracted:** Use a readable, text-based PDF. Scanned or image-only PDFs may not extract correctly.
- **Analysis times out:** The app allows up to four minutes for the workflow. Check the n8n execution and Groq response time.
