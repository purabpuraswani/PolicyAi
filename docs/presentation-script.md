# PolicyAI Presentation Script

## 1. Introduction

Our project is PolicyAI, an intelligent platform that helps citizens discover, understand, and compare government schemes easily.

Currently, government policies are scattered across multiple portals, written in complex language, and it is difficult for users to know which schemes they are eligible for.

## 2. Solution

To solve this, we built a system that combines structured datasets with Agentic AI and a RAG pipeline to provide accurate, personalized policy recommendations.

## 3. System Overview

Our system has four main layers:

1. Data Layer
2. Processing Layer
3. AI Agent Layer
4. User Interface

## 4. Data Layer

We use the Kaggle API to fetch datasets related to government schemes. This raw data is cleaned and converted into a structured JSON format.

Example structure:

```json
{
  "scheme_name": "",
  "category": "",
  "eligibility": {},
  "benefits": []
}
```

This dataset acts as the single source of truth. Our AI never generates schemes, it only explains them.

## 5. Processing Layer

### Step 1: Parsing

We parse raw data into structured fields like eligibility, benefits, documents, and application steps.

### Step 2: Chunking

We divide scheme data into smaller chunks so that the AI can process it efficiently.

### Step 3: Vectorization

We convert scheme text into embeddings, which are numerical representations created using NLP models.

### Step 4: Vector Database

These embeddings are stored in a vector database such as FAISS, enabling fast semantic search.

## 6. RAG Pipeline

We use a Retrieval-Augmented Generation pipeline.

Flow:

```text
User Query
   -> Convert to embedding
   -> Search vector database
   -> Retrieve relevant scheme data
   -> Send context to AI
   -> Generate response
```

This ensures the AI answers only based on real data, preventing hallucination.

## 7. Agentic AI System

Instead of a single chatbot, we use multiple specialized AI agents working together.

### Agent 1: Intent Agent

This agent understands the user query and extracts structured information such as category, income, age, gender, occupation, and location.

### Agent 2: Retrieval Agent

This agent retrieves relevant schemes from the vector database using semantic search.

### Agent 3: Filter Agent

This agent filters schemes based on user eligibility conditions.

### Agent 4: Reasoning Agent

This agent ranks schemes based on relevance to the user.

### Agent 5: Generation Agent

This agent generates simplified explanations of schemes in citizen-friendly language.

### Agent 6: Comparison Agent

This agent compares multiple schemes side by side across eligibility, benefits, and application process.

### Agent 7: Chat Agent

This agent acts as the orchestrator, deciding which agents to use based on the user query.

## 8. Complete Flow

```text
User enters query
   -> Intent Agent extracts filters
   -> Retrieval Agent finds schemes
   -> Filter Agent applies conditions
   -> Reasoning Agent ranks results
   -> Generation Agent explains schemes
   -> Displayed on dashboard
```

## 9. Frontend

The frontend provides a dashboard with search, chatbot, eligibility checker, and comparison tools.

## 10. Tech Stack

- Frontend: React and Tailwind CSS
- Backend: FastAPI or Node.js
- Database: MongoDB or JSON
- AI: Gemini API
- Vector DB: FAISS

## Closing Line

PolicyAI makes policy discovery simpler, more personalized, and more trustworthy by grounding every AI response in verified scheme data.