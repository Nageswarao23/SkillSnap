# SkillSnap

SkillSnap is an AI-powered course eligibility checker that analyzes a student's academic background and skills to recommend the right course. It evaluates a student's profile against course requirements and suggests better-fit alternatives when they aren't yet ready for their first choice.

## Features

- **Course Eligibility Checker** — students enter their academic background and get an instant Eligible / Not Eligible result for their chosen course, along with a confidence score.
- **Alternative Course Suggestions** — if a student isn't eligible for their chosen course, the tool automatically checks all other courses and recommends ones they already qualify for.
- **Downloadable PDF Report** — every check generates a personalized PDF with the student's results, a breakdown of any skill gaps, and an AI-generated motivational note.
- **AI Assistant** — a built-in chat assistant answers student questions about courses and eligibility.
- **Admin Dashboard** — a login-protected dashboard shows total applicants, eligibility pass rate, and course popularity stats.
- **AutoML Training Pipeline** — the underlying prediction model is trained using PyCaret, which automatically compares many machine learning algorithms and selects the best-performing one.

## Tech Stack

- **Backend:** Django, PyCaret, SHAP, ReportLab (PDF generation), Groq (LLM for natural-language notes and chat)
- **Frontend:** React (Vite)
- **Database:** SQLite (development)

## Project Structure
automl-project/
├── core/ # Django project settings
├── mlapi/ # Django app: models, views, urls
├── frontend/ # React frontend (Vite)
├── generate_eligibility_data.py # Generates training data
├── train_eligibility_model.py # Trains the eligibility prediction model
├── train_model.py # Trains the general prediction model
└── requirements.txt # Python dependencies
## Setup

### Backend

1. Create and activate a virtual environment:
```bash
   python -m venv venv311
   venv311\Scripts\Activate.ps1   # Windows PowerShell
```

2. Install dependencies:
```bash
   pip install -r requirements.txt
```

3. Create a `.env` file in the project root with your API key:
4. Generate training data and train the model:
```bash
   python generate_eligibility_data.py
   python train_eligibility_model.py
```

5. Run migrations and create an admin account:
```bash
   python manage.py makemigrations
   python manage.py migrate
   python manage.py createsuperuser
```

6. Start the Django server:
```bash
   python manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The app will be available at `http://localhost:5173`, with the backend API running at `http://localhost:8000`.

## License

Not currently licensed for reuse.