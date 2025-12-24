-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create students table
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT,
    student_id TEXT UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create assignments table
CREATE TABLE IF NOT EXISTS assignments (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id),
    filename TEXT NOT NULL,
    original_text TEXT,
    topic TEXT,
    academic_level TEXT,
    word_count INTEGER,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create analysis_results table
CREATE TABLE IF NOT EXISTS analysis_results (
    id SERIAL PRIMARY KEY,
    assignment_id INTEGER REFERENCES assignments(id),
    suggested_sources JSONB,
    plagiarism_score FLOAT,
    flagged_sections JSONB,
    research_suggestions TEXT,
    citation_recommendations TEXT,
    confidence_score FLOAT,
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create academic_sources table with vector support
CREATE TABLE IF NOT EXISTS academic_sources (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    authors TEXT,
    publication_year INTEGER,
    abstract TEXT,
    full_text TEXT,
    source_type TEXT CHECK (source_type IN ('paper', 'textbook', 'course_material')),
    embedding vector(1536)
);

-- Create indexes for better performance
CREATE INDEX idx_students_email ON students(email);
CREATE INDEX idx_assignments_student_id ON assignments(student_id);
CREATE INDEX idx_analysis_assignment_id ON analysis_results(assignment_id);
CREATE INDEX idx_sources_embedding ON academic_sources USING ivfflat (embedding vector_cosine_ops);

-- Insert sample academic sources
INSERT INTO academic_sources (title, authors, publication_year, abstract, source_type) VALUES
('Introduction to Artificial Intelligence', 'Stuart Russell, Peter Norvig', 2020, 'Comprehensive textbook covering all major areas of artificial intelligence.', 'textbook'),
('Deep Learning', 'Ian Goodfellow, Yoshua Bengio, Aaron Courville', 2016, 'Foundational textbook on deep learning methods and applications.', 'textbook'),
('Attention Is All You Need', 'Ashish Vaswani et al.', 2017, 'Introduces the Transformer model architecture for sequence transduction.', 'paper'),
('BERT: Pre-training of Deep Bidirectional Transformers', 'Jacob Devlin et al.', 2018, 'Introduces BERT model for language understanding.', 'paper'),
('Machine Learning Course Materials', 'Stanford University', 2023, 'Course materials for CS229 Machine Learning.', 'course_material');