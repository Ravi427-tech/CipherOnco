from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, PageBreak, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors

output = 'ML_Model_Details_CareAI_Detailed.pdf'
styles = getSampleStyleSheet()

h1 = ParagraphStyle('H1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=20, leading=24, spaceAfter=12)
h2 = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Helvetica-Bold', fontSize=14, leading=18, spaceAfter=8)
body = ParagraphStyle('Body', parent=styles['BodyText'], fontName='Helvetica', fontSize=10.5, leading=14, spaceAfter=5, alignment=1)
small = ParagraphStyle('Small', parent=styles['BodyText'], fontName='Helvetica', fontSize=9, leading=12, spaceAfter=4)
label = ParagraphStyle('Label', parent=styles['BodyText'], fontName='Helvetica-Bold', fontSize=10.5, leading=14, spaceAfter=3)

story = []

story.append(Paragraph('CareAI Oncology Project: ML Models Used', h1))
story.append(Paragraph('This document provides a detailed summary of the machine learning and AI components used in the project. The project is a multi-agent oncology workflow with a medical imaging classifier, retrieval-based knowledge layer, and LLM-based assistant models.', body))
story.append(Spacer(1, 0.15 * inch))

story.append(Paragraph('1. Overview', h2))
story.append(Paragraph('The system is not built around a single universal ML model. Instead, it uses multiple AI components:', body))
rows = [
    ['Component', 'Type', 'Role in project'],
    ['SigLIP brain MRI classifier', 'Vision model', 'Classifies brain MRI scans into tumor/no tumor categories'],
    ['Google Gemini', 'LLM', 'Doctor/patient conversational assistant'],
    ['Groq models', 'LLM', 'Alternative LLM provider for AI copilot'],
    ['SHAP', 'Explainability method', 'Explains model decisions via feature importance'],
    ['RAG / ChromaDB', 'Retrieval layer', 'Provides clinical context for prompts']
]

table = Table(rows, colWidths=[2.4 * inch, 1.5 * inch, 3.8 * inch])
table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f3a5f')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 9),
]))
story.append(table)
story.append(Spacer(1, 0.25 * inch))

story.append(Paragraph('2. Main Medical Imaging Model: SigLIP Brain MRI Classifier', h2))
story.append(Paragraph('The primary ML model used for scan analysis is loaded in backend/app/services/prediction_service.py.', body))
model1 = [
    'Model / ID: prithivMLmods/BrainTumor-Classification-Mini',
    'Framework: Hugging Face Transformers',
    'Core architecture: SiglipForImageClassification',
    'Loader: AutoImageProcessor.from_pretrained(...) and SiglipForImageClassification.from_pretrained(...)',
    'Pinned revision: 5a5e360e43dc41cd21fe58ce37a74e7e5c7b11bd',
    'Purpose: classify MRI slices into research categories for brain tumor analysis',
    'Classes: No Tumor, Glioma, Meningioma, Pituitary',
    'Inference flow: preprocess image -> run model -> softmax -> choose argmax label -> return confidence score',
    'Used by: detection_agent.analyze_scan() in backend/app/agents/detection_agent.py',
    'Important note: this is described in README.md as a pinned pretrained research classifier for demonstration purposes, not a clinical diagnosis tool.'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in model1], bulletType='bullet'))
story.append(Spacer(1, 0.15 * inch))

story.append(Paragraph('3. LLM Models Used for AI Copilot and Chat', h2))
story.append(Paragraph('The conversational assistant is not using the SigLIP image model. It uses external language models configured in backend/app/core/config.py and backend/app/services/rag_service.py.', body))

story.append(Paragraph('3.1 Google Gemini', label))
llm1 = [
    'Model name: gemini-2.5-flash',
    'Used for: doctor and patient chat assistant',
    'Configured in: Settings.GEMINI_MODEL',
    'Source: backend/app/core/config.py',
    'Runtime flow: generate_content(...) through Google GenAI client'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in llm1], bulletType='bullet'))

story.append(Paragraph('3.2 Groq Models', label))
llm2 = [
    'Default configured model: openai/gpt-oss-120b',
    'Alternate model in code: qwen/qwen3.8-27b',
    'Used for: AI clinical copilot response generation',
    'Runtime flow: Groq client -> chat.completions.create(...)',
    'Source: backend/app/services/rag_service.py'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in llm2], bulletType='bullet'))

story.append(Paragraph('4. Retrieval and Knowledge Layer', h2))
story.append(Paragraph('This part does not train a model, but it retrieves contextual information for the AI pipeline.', body))
retrieval = [
    'Technology: ChromaDB vector store',
    'Source: backend/app/services/vector_store.py',
    'Agent: Knowledge Agent in backend/app/agents/knowledge_agent.py',
    'Purpose: query operator-verified clinical reference excerpts and local knowledge',
    'Used with: RAG prompts for doctor responses and evidence lookup'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in retrieval], bulletType='bullet'))

story.append(Paragraph('5. SHAP Explainability', h2))
story.append(Paragraph('SHAP is used as an explainability method on top of the imaging model, not as a separate model.', body))
shap = [
    'Source: backend/app/services/prediction_service.py',
    'Function: generate_shap_explanation(...)',
    'Purpose: compute feature importance and attribution map for model output',
    'Output: top features and heatmap-style explanation visualizations',
    'Role: interpretability layer, not a replacement for classification'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in shap], bulletType='bullet'))

story.append(Paragraph('6. Multi-Agent Workflow Model Roles', h2))
story.append(Paragraph('The project uses a multi-agent architecture where each agent performs a different function, and only some agents invoke ML models.', body))
agentlist = [
    'Detection Agent: calls the SigLIP MRI classifier',
    'Knowledge Agent: performs retrieval over vector database and local references',
    'Clinical Trials Agent: searches clinical trials repository data',
    'Patient Care Agent: performs symptom monitoring and care-plan logic',
    'Orchestrator: coordinates the workflow; not itself a model',
    'Treatment Agent: workflow planning role, does not generate medical decisions automatically'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in agentlist], bulletType='bullet'))

story.append(Paragraph('7. Final Summary', h2))
story.append(Paragraph('The key ML models in this project are:', body))
summary = [
    'SigLIP brain MRI classifier: prithivMLmods/BrainTumor-Classification-Mini',
    'Google Gemini: gemini-2.5-flash',
    'Groq: openai/gpt-oss-120b (default)',
    'Groq: qwen/qwen3.8-27b (alternate)',
    'SHAP for explainability of the image classifier'
]
story.append(ListFlowable([ListItem(Paragraph(item, body), bulletType='bullet', value='•') for item in summary], bulletType='bullet'))
story.append(Spacer(1, 0.2 * inch))
story.append(Paragraph('8. Source References', h2))
refs = [
    'README.md',
    'backend/app/services/prediction_service.py',
    'backend/app/services/rag_service.py',
    'backend/app/core/config.py',
    'backend/app/agents/detection_agent.py',
    'backend/app/agents/knowledge_agent.py',
    'backend/app/agents/orchestrator.py'
]
story.append(ListFlowable([ListItem(Paragraph(item, small), bulletType='bullet', value='•') for item in refs], bulletType='bullet'))

story.append(Paragraph('This report is based on the project source code and configuration files, and is intended for documentation and review purposes.', small))

pdf = SimpleDocTemplate(output, pagesize=A4, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.5 * inch, bottomMargin=0.5 * inch)
pdf.build(story)
print('Generated detailed PDF:', output)
