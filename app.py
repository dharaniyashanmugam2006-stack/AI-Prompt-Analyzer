from flask import Flask, render_template, request, make_response, redirect, url_for, session
from groq import Groq
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import io
import datetime
import json
import os

app = Flask(__name__)
app.secret_key = "dharaniya_ai_prompt_analyzer_2026"

client = Groq(api_key="YOUR_API_KEY")

# Simple file based storage
USERS_FILE = "users.json"
HISTORY_FILE = "history.json"

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f)

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_history(history):
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f)

def analyze_with_groq(prompt):
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "user",
                "content": f"""Analyze this prompt using TCOF method:
Prompt: "{prompt}"
You must respond in exactly this format:
SCORE: [number between 0-100]
TASK: [analyze if task is clear]
CONTEXT: [analyze if context is given]
OUTPUT: [analyze if output format is specified]
EXAMPLES: [analyze if examples are given]
IMPROVED: [write improved version of prompt]"""
            }
        ],
        temperature=0.7,
        max_tokens=1024
    )
    return completion.choices[0].message.content

# Landing page
@app.route('/')
def landing():
    return render_template('landing.html')

# Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        users = load_users()
        if username in users:
            return render_template('register.html',
                                   error="Username already exists!")
        users[username] = {
            'email': email,
            'password': password
        }
        save_users(users)
        return render_template('register.html',
                               success="Account created! Please login!")
    return render_template('register.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        users = load_users()
        if username in users and users[username]['password'] == password:
            session['username'] = username
            return redirect(url_for('dashboard'))
        return render_template('login.html',
                               error="Wrong username or password!")
    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('landing'))

# Dashboard
@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    username = session['username']
    history = load_history()
    user_history = history.get(username, [])
    total_prompts = len(user_history)
    avg_score = 0
    best_score = 0
    scores_list = []
    labels_list = []
    if user_history:
        scores = [item['score'] for item in user_history]
        avg_score = round(sum(scores) / len(scores))
        best_score = max(scores)
        scores_list = scores[-10:]
        labels_list = [f"#{i+1}" for i in range(len(scores_list))]
    return render_template('dashboard.html',
                           username=username,
                           history=user_history[-10:],
                           total_prompts=total_prompts,
                           avg_score=avg_score,
                           best_score=best_score,
                           scores_list=scores_list,
                           labels_list=labels_list)

# Analyze page
@app.route('/analyze_page')
def analyze_page():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')

# Analyze
@app.route('/analyze', methods=['POST'])
def analyze():
    if 'username' not in session:
        return redirect(url_for('login'))
    prompt = request.form['prompt']
    try:
        response_text = analyze_with_groq(prompt)
        lines = response_text.strip().split('\n')
        score = 0
        feedback = []
        improved = ""
        for line in lines:
            line = line.strip()
            if line.startswith('SCORE:'):
                try:
                    nums = ''.join(c for c in line if c.isdigit())
                    score = int(nums[:2]) if nums else 50
                except:
                    score = 50
            elif line.startswith('TASK:'):
                feedback.append("Task: " + line[5:].strip())
            elif line.startswith('CONTEXT:'):
                feedback.append("Context: " + line[8:].strip())
            elif line.startswith('OUTPUT:'):
                feedback.append("Output: " + line[7:].strip())
            elif line.startswith('EXAMPLES:'):
                feedback.append("Examples: " + line[9:].strip())
            elif line.startswith('IMPROVED:'):
                improved = line[9:].strip()

        # Save to history
        username = session['username']
        history = load_history()
        if username not in history:
            history[username] = []
        history[username].append({
            'prompt': prompt,
            'score': score,
            'improved': improved,
            'date': datetime.datetime.now().strftime('%d-%m-%Y %H:%M')
        })
        save_history(history)

        return render_template('result.html',
                               prompt=prompt,
                               score=score,
                               feedback=feedback,
                               improved=improved)
    except Exception as e:
        return f"Error: {str(e)}"

# Download PDF
@app.route('/download', methods=['POST'])
def download():
    prompt = request.form['prompt']
    score = request.form['score']
    feedback_items = request.form.getlist('feedback')
    improved = request.form['improved']
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter,
                            rightMargin=inch,
                            leftMargin=inch,
                            topMargin=inch,
                            bottomMargin=inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=24,
        textColor=colors.HexColor('#e94560'),
        spaceAfter=10,
        alignment=1
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#0f3460'),
        spaceAfter=8
    )
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        spaceAfter=6,
        leading=16
    )
    score_style = ParagraphStyle(
        'ScoreStyle',
        parent=styles['Normal'],
        fontSize=18,
        textColor=colors.HexColor('#e94560'),
        spaceAfter=10,
        alignment=1
    )
    story = []
    story.append(Paragraph("AI Prompt Analyzer Report", title_style))
    story.append(Spacer(1, 0.2*inch))
    date_str = datetime.datetime.now().strftime('%d-%m-%Y %H:%M')
    story.append(Paragraph(f"Generated: {date_str}", normal_style))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(f"TCOF Score: {score}%", score_style))
    story.append(Spacer(1, 0.2*inch))
    s = int(score)
    if s >= 90:
        grade = "Perfect Prompt!"
    elif s >= 75:
        grade = "Good Prompt!"
    elif s >= 50:
        grade = "Average Prompt!"
    else:
        grade = "Needs Improvement!"
    story.append(Paragraph(f"Grade: {grade}", heading_style))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Your Prompt:", heading_style))
    story.append(Paragraph(prompt, normal_style))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Detailed Feedback:", heading_style))
    for item in feedback_items:
        clean_item = item.encode('ascii', 'ignore').decode('ascii')
        story.append(Paragraph(f"- {clean_item}", normal_style))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Improved Prompt Suggestion:", heading_style))
    clean_improved = improved.encode('ascii', 'ignore').decode('ascii')
    story.append(Paragraph(clean_improved, normal_style))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("Generated by AI Prompt Analyzer", normal_style))
    story.append(Paragraph("Built by Dharaniya | Google AI Essentials Project", normal_style))
    doc.build(story)
    buffer.seek(0)
    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'attachment; filename=prompt_analysis_report.pdf'
    return response

if __name__ == '__main__':
    app.run(debug=True)