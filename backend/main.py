from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
import os
import uuid
import shutil
from datetime import datetime

from . import auth, models
from .rag_service import rag_service

# Initialize FastAPI
app = FastAPI(
    title="Academic Assignment Helper API",
    description="RAG-powered assignment analysis and plagiarism detection",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# In-memory storage for demo (use database in production)
users_db = {}
assignments_db = {}
analysis_db = {}

# Create uploads directory
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ========== AUTHENTICATION ENDPOINTS ==========

@app.post("/auth/register")
async def register_user(
    email: str = Form(...),
    password: str = Form(...),
    full_name: str = Form(...),
    student_id: str = Form(...)
):
    """Register a new student account"""
    
    # Check if user already exists
    if email in users_db:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password
    password_hash = auth.get_password_hash(password)
    
    # Store user
    users_db[email] = {
        "email": email,
        "password_hash": password_hash,
        "full_name": full_name,
        "student_id": student_id,
        "created_at": datetime.now().isoformat()
    }
    
    # Create JWT token
    access_token = auth.create_access_token(data={"sub": email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "message": "Registration successful"
    }

@app.post("/auth/login")
async def login_user(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login and get JWT token"""
    
    user = users_db.get(form_data.username)
    
    # Check if user exists
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Verify password
    if not auth.verify_password(form_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Create JWT token
    access_token = auth.create_access_token(data={"sub": form_data.username})
    
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

# ========== HELPER FUNCTIONS ==========

def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict[str, Any]:
    """Get current user from JWT token"""
    try:
        payload = auth.decode_token(token)
        email = payload.get("sub")
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )
        
        user = users_db.get(email)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )

def save_uploaded_file(file: UploadFile) -> str:
    """Save uploaded file and return file path"""
    
    # Generate unique filename
    file_ext = os.path.splitext(file.filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    
    return file_path

# ========== MAIN ENDPOINTS ==========

@app.post("/upload")
async def upload_assignment(
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Upload assignment for analysis"""
    
    # Validate file type
    allowed_extensions = ['.pdf', '.docx', '.doc', '.txt']
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file_ext} not allowed. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Save file
    file_path = save_uploaded_file(file)
    
    # Generate analysis ID
    analysis_id = str(uuid.uuid4())
    
    # Store assignment info
    assignments_db[analysis_id] = {
        "id": analysis_id,
        "student_email": current_user["email"],
        "filename": file.filename,
        "file_path": file_path,
        "uploaded_at": datetime.now().isoformat(),
        "status": "pending"
    }
    
    # Trigger n8n workflow
    workflow_id = rag_service.trigger_n8n_workflow(
        file_path=file_path,
        student_data=current_user
    )
    
    # Store initial analysis
    analysis_db[analysis_id] = {
        "id": analysis_id,
        "assignment_id": analysis_id,
        "workflow_id": workflow_id,
        "status": "processing",
        "created_at": datetime.now().isoformat()
    }
    
    return {
        "job_id": analysis_id,
        "message": "Assignment uploaded successfully. Analysis in progress.",
        "filename": file.filename,
        "workflow_id": workflow_id
    }

@app.get("/analysis/{analysis_id}")
async def get_analysis(
    analysis_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get analysis results"""
    
    # Check if analysis exists
    analysis = analysis_db.get(analysis_id)
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    # Check if user owns this analysis
    assignment = assignments_db.get(analysis_id)
    if not assignment or assignment["student_email"] != current_user["email"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # If analysis is still processing, return status
    if analysis.get("status") == "processing":
        return {
            "id": analysis_id,
            "status": "processing",
            "message": "Analysis is still in progress",
            "workflow_id": analysis.get("workflow_id")
        }
    
    # Return mock analysis results (in production, fetch from database)
    return {
        "id": analysis_id,
        "assignment_id": analysis_id,
        "suggested_sources": [
            {
                "title": "Sample Academic Paper",
                "authors": "John Doe et al.",
                "year": 2023,
                "relevance": 0.95
            }
        ],
        "plagiarism_score": 0.12,
        "flagged_sections": [],
        "research_suggestions": "Consider exploring additional case studies for deeper analysis.",
        "citation_recommendations": "Use APA 7th edition format for citations.",
        "confidence_score": 0.89,
        "analyzed_at": datetime.now().isoformat()
    }

@app.get("/sources")
async def search_sources(
    query: str,
    top_k: int = 5,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Search academic sources via RAG"""
    
    if not query or len(query.strip()) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query must be at least 3 characters long"
        )
    
    # Search for similar sources
    sources = rag_service.search_similar_sources(query, top_k)
    
    return {
        "query": query,
        "count": len(sources),
        "sources": sources
    }

# ========== HEALTH & INFO ENDPOINTS ==========

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "academic-assignment-helper",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "message": "Academic Assignment Helper API",
        "version": "1.0.0",
        "endpoints": {
            "auth": {
                "register": "POST /auth/register",
                "login": "POST /auth/login"
            },
            "assignment": {
                "upload": "POST /upload",
                "get_analysis": "GET /analysis/{id}"
            },
            "rag": {
                "search_sources": "GET /sources"
            }
        }
    }

# Run the application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)