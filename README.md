
# AI Resume Shortlister & Skill Gap Analyzer


An AI-powered recruitment support system that automates resume shortlisting, performs skill gap analysis, recommends upskilling resources, and provides an integrated resume builder.

--------------------------------------------------------------------

##  Objectives

* Automate resume screening using NLP-based skill extraction
* Rank candidates fairly using similarity scoring
* Analyze skill gaps between resumes and job descriptions
* Provide course recommendations for missing skills
* Enable easy resume creation via an integrated Resume Builder

-------------------------------------------------------------------

##  Abstract

This system leverages **Natural Language Processing (NLP)** to extract and analyze candidate skills from resumes. It compares extracted skills with job description requirements and generates an objective matching score to shortlist candidates.

The platform also identifies missing skills and provides course recommendations to improve employability. Additionally, it integrates a template-based Resume Builder for quick and structured resume creation.

--------------------------------------------------------------------

##  Key Features

### 1️⃣ AI Resume Shortlisting

* Resume upload (PDF/DOCX parsing)
* NLP-based skill extraction
* Job description parsing
* Cosine similarity scoring
* Automatic candidate ranking

---

### 2️⃣ Skill Gap Analyzer

* Compares extracted skills vs required skills
* Identifies missing competencies
* Displays match percentage
* Suggests upskilling courses

---

### 3️⃣ Integrated Resume Builder

* Template-based resume creation
* Structured input form
* Automatic formatting
* ATS-friendly layout

--------------------------------------------------------------------

##  Novelty of the Work

* Integrated Resume Builder + AI Shortlisting in one system
* Semantic matching instead of basic keyword matching
* AI-powered skill gap detection
* Candidate-focused insights
* Complete end-to-end recruitment pipeline

---

##  System Architecture

```text
Resume Upload / Job Description Input
                ↓
        NLP Preprocessing
 (Cleaning → Tokenization → Skill Extraction)
                ↓
       Cosine Similarity Scoring
                ↓
  Candidate Ranking + Skill Gap Report
                ↓
 Course Recommendation + Resume Builder
```

---

##  Tech Stack

### 🔹 Backend

* Python 3.x
* Flask Framework
* SQLite Database

### 🔹 AI / NLP

* spaCy
* NLTK
* Cosine Similarity (Vector-based matching)

### 🔹 Frontend

* HTML
* CSS
* JavaScript
* Jinja Templating

### 🔹 Development Tools

* VS Code

## ⚙️ Methodology

1. **Data Collection**
   Sample resumes & job descriptions collected.

2. **Pre-processing**

   * Text cleaning
   * Tokenization
   * Skill extraction using spaCy

3. **Matching Algorithm**

   * Convert text to vectors
   * Compute cosine similarity
   * Apply weighted scoring

4. **Skill Gap Analysis**

   * Compare required vs extracted skills
   * Identify missing skills

5. **Recommendation System**

   * Suggest courses for missing skills

6. **Web Integration**

   * Flask backend
   * HTML/CSS/JS frontend

7. **Testing**

   * Unit Testing
   * Integration Testing
   * System Testing

---

## 📊 Core Algorithm

* Preprocess resume & job description text
* Extract relevant skills using NLP
* Generate TF-IDF vectors
* Compute cosine similarity score
* Rank candidates based on match %
* Output missing skills + recommendations

---

## 🖥️ Functional Requirements

### Company Module

* Login
* Post jobs
* View ranked applicants

### Candidate Module

* Login
* Upload resume
* Apply to jobs
* View skill gap analysis

---

## 🔐 Non-Functional Requirements

* Secure role-based authentication
* Fast NLP processing
* Efficient database queries
* User-friendly UI
* Scalable storage

---

## 🧪 Testing & Validation

* Unit Testing – NLP module, login, parser
* Integration Testing – Database + Backend + UI
* System Testing – Full candidate-to-selection pipeline
* Error Handling – Invalid upload, empty resume, etc.

Majority workflows passed successfully.

---

## 📈 Results

* Successfully automated resume shortlisting
* Reduced manual recruitment effort
* Improved fairness using objective similarity scoring
* Provided personalized skill improvement suggestions
* Enhanced recruitment decision quality

---

## 🔮 Future Enhancements

* Automated interview scheduling
* Real-time job market analytics
* Multi-language resume support
* AI-based interview feedback scoring
* Cloud deployment for scalability
* Mobile application support


