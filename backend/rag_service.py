import os
import json
from typing import List, Dict, Any
import openai
import requests

class RAGService:
    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.n8n_webhook_url = os.getenv("N8N_WEBHOOK_URL")
        
        if self.openai_api_key:
            openai.api_key = self.openai_api_key
    
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text using OpenAI"""
        if not self.openai_api_key:
            # Return dummy embedding for testing
            return [0.0] * 1536
        
        try:
            response = openai.embeddings.create(
                model="text-embedding-ada-002",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Error generating embedding: {e}")
            return [0.0] * 1536
    
    def search_similar_sources(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar academic sources"""
        # For now, return mock data
        # In production, this would query a vector database
        
        mock_sources = [
            {
                "id": 1,
                "title": "Introduction to Machine Learning",
                "authors": "Andrew Ng",
                "publication_year": 2018,
                "abstract": "A comprehensive introduction to machine learning concepts and algorithms.",
                "source_type": "textbook",
                "similarity_score": 0.95
            },
            {
                "id": 2,
                "title": "Deep Learning for Natural Language Processing",
                "authors": "Yoav Goldberg",
                "publication_year": 2020,
                "abstract": "Advanced techniques for NLP using deep learning models.",
                "source_type": "paper",
                "similarity_score": 0.88
            },
            {
                "id": 3,
                "title": "Data Structures and Algorithms",
                "authors": "Robert Sedgewick",
                "publication_year": 2019,
                "abstract": "Fundamental data structures and algorithm analysis.",
                "source_type": "textbook",
                "similarity_score": 0.75
            }
        ]
        
        return mock_sources[:top_k]
    
    def trigger_n8n_workflow(self, file_path: str, student_data: Dict[str, Any]) -> str:
        """Trigger n8n workflow for analysis"""
        if not self.n8n_webhook_url:
            return "n8n_webhook_not_configured"
        
        try:
            payload = {
                "file_path": file_path,
                "student_email": student_data.get("email"),
                "student_id": student_data.get("student_id"),
                "timestamp": student_data.get("uploaded_at")
            }
            
            response = requests.post(self.n8n_webhook_url, json=payload)
            if response.status_code == 200:
                return response.json().get("workflow_id", "unknown")
            else:
                return f"error_{response.status_code}"
        except Exception as e:
            return f"exception_{str(e)}"
    
    def analyze_plagiarism(self, text: str) -> Dict[str, Any]:
        """Analyze text for potential plagiarism"""
        # Mock plagiarism analysis
        # In production, this would compare against database
        
        return {
            "plagiarism_score": 0.15,  # 15% similarity
            "flagged_sections": [
                {
                    "text": "Machine learning is a subset of artificial intelligence.",
                    "similarity": 0.92,
                    "source": "Introduction to AI, 2021"
                }
            ],
            "confidence_score": 0.89
        }

# Create global instance
rag_service = RAGService()