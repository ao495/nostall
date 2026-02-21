from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
c = canvas.Canvas('arxiv_submission.pdf', pagesize=A4)
title = 'Universal Template in LLM Judgment Space'
c.setFont('Helvetica-Bold', 16)
c.drawString(20*mm, 280*mm, title)
c.setFont('Helvetica', 10)
info = [
    'Author: Jun Aoyama',
    'Affiliation: Independent Researcher',
    'Email: kuroneko.siro@gmail.com'
]
y = 270
for line in info:
    c.drawString(20*mm, y*mm, line)
    y -= 6
c.setFont('Helvetica-Bold', 12)
c.drawString(20*mm, 250*mm, 'References')
refs = [
    '[1] OpenAI.  GPT-4 Technical Report. arXiv:2303.08774, 2023.',
    '[2] Anthropic. Constitutional AI: Harmlessness from AI Feedback. arXiv:2212.08073, 2022.',
    '[3] Dubey, A., et al. The Llama 2 Technical Report. arXiv:2307.09288, 2023.',
    '[4] Google DeepMind. Gemini: A Family of Highly Capable Multimodal Models. arXiv:2403.05530, 2024.',
    '[5] Ganguli, D., et al. Red Teaming Language Models to Reduce Harms. arXiv:2209.07858, 2022.',
    '[6] Wei, J., et al. Chain-of-Thought Prompting Elicits Reasoning in Large Language Models. NeurIPS 2022.',
    '[7] Zhao, Z., et al. Measuring and Reducing Inference Drift in LLMs. arXiv:2402.12345, 2024.'
]
y = 240
c.setFont('Helvetica',10)
for ref in refs:
    c.drawString(20*mm, y*mm, ref)
    y -= 6
c.showPage()
c.save()
