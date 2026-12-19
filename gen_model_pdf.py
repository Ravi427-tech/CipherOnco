from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

output = 'ML_Model_Details_CareAI.pdf'
styles = getSampleStyleSheet()
heading = ParagraphStyle('Heading1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=18, leading=22, spaceAfter=12)
sub = ParagraphStyle('Sub', parent=styles['BodyText'], fontName='Helvetica-Bold', fontSize=11, leading=14, spaceAfter=6)
body = ParagraphStyle('Body', parent=styles['BodyText'], fontName='Helvetica', fontSize=10, leading=13, spaceAfter=5)

story = []
story.append(Paragraph('CareAI Oncology - ML Models Used in the Project', heading))
story.append(Paragraph('This document summarizes the machine learning and AI components used in the project, based on the codebase and configuration files.', body))
story.append(Spacer(1, 0.2 * inch))

sections = [
    (
        '1. SigLIP Brain MRI Classification Model',
        [
            'Role: Primary medical image classification model for brain MRI scan analysis.',
            'Source file: backend/app/services/prediction_service.py',
            'Model ID: prithivMLmods/BrainTumor-Classification-Mini',
            'Framework: Hugging Face Transformers',
            'Loaded using: AutoImageProcessor.from_pretrained(...) and SiglipForImageClassification.from_pretrained(...)',
            'Pinned revision: 5a5e360e43dc41cd21fe58ce37a74e7e5c7b11bd',
            'Classes: No Tumor, Glioma, Meningioma, Pituitary',
            'Purpose: Detects and classifies a selected brain MRI slice as a research prototype; not a clinical decision-making tool.',
            'Agent: Detection Agent (backend/app/agents/detection_agent.py)'
        ]
    ),
    (
        '2. Google Gemini LLM',
        [
            'Role: AI clinical assistant / conversational copilot.',
            'Source file: backend/app/core/config.py and backend/app/services/rag_service.py',
            'Default model: gemini-2.5-flash',
            'Used for: doctor/patient chat, retrieval-augmented responses, and clinical copilot assistance.',
            'Status: external cloud LLM provider model.'
        ]
    ),
    (
        '3. Groq LLMs',
        [
            'Role: Alternative / additional LLM provider for the clinical assistant.',
            'Source file: backend/app/core/config.py and backend/app/services/rag_service.py',
            'Default configured model: openai/gpt-oss-120b',
            'Alternate model referenced in code: qwen/qwen3.8-27b',
            'Used for: doctor AI co-pilot and patient support responses.'
        ]
    ),
    (
        '4. RAG / Vector Retrieval Layer',
        [
            'Role: Retrieval-augmented generation (RAG) support layer, not a trainable model itself.',
            'Source file: backend/app/services/rag_service.py and backend/app/services/vector_store.py',
            'Technology: ChromaDB vector store',
            'Purpose: searches clinical knowledge and locally verified reference excerpts for context in prompts.'
        ]
    ),
    (
        '5. SHAP Explainability',
        [
            'Role: Explainability method applied to the image model outputs.',
            'Source file: backend/app/services/prediction_service.py',
            'Purpose: generates top feature importance and heatmap-style attribution maps to support interpretability.',
            'Note: SHAP is not a separate prediction model; it explains the decision of the SigLIP classifier.'
        ]
    ),
    (
        '6. Multi-Agent Workflow Summary',
        [
            'Detection Agent: runs the SigLIP brain MRI classifier.',
            'Knowledge Agent: queries retrieval / local clinical evidence.',
            'Clinical Trials Agent: searches public trial registry records without healthcare eligibility assessment.',
            'Patient Care Agent: performs symptom monitoring and reminders.',
            'Orchestrator: coordinates the workflow but is not a model itself.'
        ]
    ),
    (
        '7. Important Note',
        [
            'The project README states that this is a local demonstration application and a research prototype, not a hospital-grade EHR or medical device.',
            'The scan classifier is designed for research demonstration only and should not be used for real diagnosis or treatment decisions.'
        ]
    )
]

for title, bullets in sections:
    story.append(Paragraph(title, sub))
    story.append(ListFlowable([ListItem(Paragraph(b, body), bulletType='bullet', value='•') for b in bullets], bulletType='bullet'))
    story.append(Spacer(1, 0.12 * inch))

pdf = SimpleDocTemplate(output, pagesize=A4, leftMargin=0.5 * inch, rightMargin=0.5 * inch, topMargin=0.5 * inch, bottomMargin=0.5 * inch)
pdf.build(story)
print('Generated:', output)
