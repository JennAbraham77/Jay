from sentence_transformers import SentenceTransformer
import numpy as np

# Load pre-trained model (small and fast)
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# Define a basic skill set
SKILL_SET = {"python", "java", "sql", "machine learning", "nlp", "flask"}

# ----------------- Skill Extraction -----------------
def extract_skills(text):
    """
    Extract skills based on keyword matching.
    Can be extended later with embeddings-based extraction.
    """
    text_lower = text.lower()
    return {skill for skill in SKILL_SET if skill in text_lower}


# ----------------- Resume Scoring -----------------
def score_resume(resume_text, jd_text):
    """
    Compute similarity between resume and job description using embeddings.
    Returns a float score between 0 and 1.
    """
    resume_emb = model.encode(resume_text)
    jd_emb = model.encode(jd_text)

    # Cosine similarity
    score = np.dot(resume_emb, jd_emb) / (np.linalg.norm(resume_emb) * np.linalg.norm(jd_emb))
    return float(score)


# ----------------- Course Recommendations -----------------
def suggest_courses(missing_skills):
    """
    Suggest courses for missing skills (placeholder for now).
    Can be extended to fetch dynamically from APIs.
    """
    courses_db = {
        "python": ["Python for Everybody - Coursera", "Complete Python Bootcamp - Udemy"],
        "machine learning": ["Machine Learning - Andrew Ng", "Deep Learning Specialization - Coursera"],
        "flask": ["Flask Mega-Tutorial - Miguel Grinberg"],
        "java": ["Java Programming Masterclass - Udemy"],
        "sql": ["SQL for Data Science - Coursera"],
        "nlp": ["Natural Language Processing - Coursera"]
    }

    recommendations = {}
    for skill in missing_skills:
        recommendations[skill] = courses_db.get(skill, ["Search online courses for " + skill])

    return recommendations
