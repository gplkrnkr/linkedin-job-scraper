import re
from datetime import datetime
from collections import defaultdict
import string
from typing import Dict, List, Set, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import spacy
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

class NLPJobClassifier:
    def __init__(self):
        # Download required NLTK data
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt')
        try:
            nltk.data.find('corpora/stopwords')
        except LookupError:
            nltk.download('stopwords')
        try:
            nltk.data.find('corpora/wordnet')
        except LookupError:
            nltk.download('wordnet')
            
        # Load spaCy model
        try:
            self.nlp = spacy.load('en_core_web_sm')
        except OSError:
            print("Downloading spaCy model...")
            spacy.cli.download('en_core_web_sm')
            self.nlp = spacy.load('en_core_web_sm')
        
        self.stop_words = set(stopwords.words('english'))
        self.lemmatizer = WordNetLemmatizer()
        self.vectorizer = TfidfVectorizer(stop_words='english')
        
        # Initialize industry patterns
        self._initialize_patterns()
        
    def _initialize_patterns(self):
        """Initialize industry patterns and create TF-IDF vectors for each industry"""
        self.industry_patterns = {
            'Technology': {
                'keywords': {
                    'software', 'tech', 'it', 'development', 'programming', 'digital', 'devops', 
                    'cloud', 'data', 'ai', 'ml', 'artificial intelligence', 'machine learning',
                    'web', 'app', 'backend', 'frontend', 'fullstack', 'database', 'cyber security'
                },
                'roles': {
                    'developer', 'engineer', 'programmer', 'architect', 'analyst', 'administrator',
                    'devops', 'security', 'data scientist', 'software engineer', 'tech lead'
                }
            },
            # ... [previous industry patterns remain the same]
        }
        
        # Create industry corpus for TF-IDF
        industry_corpus = []
        self.industry_labels = []
        
        for industry, patterns in self.industry_patterns.items():
            # Combine keywords and roles into a single document
            industry_doc = ' '.join(list(patterns['keywords']) + list(patterns['roles']))
            industry_corpus.append(industry_doc)
            self.industry_labels.append(industry)
            
        # Create TF-IDF vectors for industries
        self.industry_vectors = self.vectorizer.fit_transform(industry_corpus)

    def preprocess_text(self, text: str) -> str:
        """
        Preprocess text using NLP techniques
        """
        # Convert to lowercase
        text = text.lower()
        
        # Tokenize
        tokens = word_tokenize(text)
        
        # Remove stopwords and punctuation
        tokens = [token for token in tokens 
                 if token not in self.stop_words and token not in string.punctuation]
        
        # Lemmatize
        tokens = [self.lemmatizer.lemmatize(token) for token in tokens]
        
        return ' '.join(tokens)

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Extract named entities using spaCy
        """
        doc = self.nlp(text)
        entities = defaultdict(list)
        
        for ent in doc.ents:
            entities[ent.label_].append(ent.text)
            
        return entities

    def calculate_similarity(self, text: str, industry_patterns: Dict[str, Set[str]]) -> Dict[str, float]:
        """
        Calculate similarity scores between text and industry patterns
        """
        # Create TF-IDF vector for input text
        text_vector = self.vectorizer.transform([text])
        
        # Calculate cosine similarity with each industry
        similarities = cosine_similarity(text_vector, self.industry_vectors)
        
        # Create similarity dictionary
        similarity_dict = {industry: float(score) 
                         for industry, score in zip(self.industry_labels, similarities[0])}
        
        return similarity_dict

    def extract_experience_nlp(self, text: str) -> Tuple[str, float]:
        """
        Extract experience level using NLP techniques
        """
        doc = self.nlp(text)
        
        # Experience-related patterns
        experience_indicators = {
            'Fresher': ['fresher', 'fresh graduate', 'entry level', 'no experience'],
            'Entry Level': ['junior', 'entry level', '1-2 years', 'beginner'],
            'Mid Level': ['mid level', 'intermediate', '3-5 years', 'experienced'],
            'Senior Level': ['senior', 'lead', 'principal', 'architect', '5+ years', 'expert']
        }
        
        # Calculate scores for each level
        scores = defaultdict(float)
        
        # Check for explicit year mentions
        year_pattern = r'(\d+)[\+]?\s*(?:years?|yrs?)'
        year_matches = re.findall(year_pattern, text.lower())
        
        if year_matches:
            years = max(int(y) for y in year_matches)
            if years == 0:
                scores['Fresher'] += 1.0
            elif years <= 2:
                scores['Entry Level'] += 1.0
            elif years <= 5:
                scores['Mid Level'] += 1.0
            else:
                scores['Senior Level'] += 1.0
        
        # Process text for other indicators
        processed_text = self.preprocess_text(text)
        
        for level, indicators in experience_indicators.items():
            for indicator in indicators:
                if indicator in processed_text:
                    scores[level] += 0.5
        
        # Get entities
        entities = self.extract_entities(text)
        
        # Check for position seniority in job titles
        if entities.get('ORG') or entities.get('PERSON'):
            for entity in entities.get('ORG', []) + entities.get('PERSON', []):
                entity_lower = entity.lower()
                if any(word in entity_lower for word in ['senior', 'lead', 'head']):
                    scores['Senior Level'] += 0.3
                elif any(word in entity_lower for word in ['junior', 'trainee']):
                    scores['Entry Level'] += 0.3
        
        # Get the highest scoring level
        if scores:
            max_level = max(scores.items(), key=lambda x: x[1])
            return max_level
        
        return ('Not Specified', 0.0)

    def classify_job(self, role: str, description: str) -> Dict[str, any]:
        """
        Classify job using NLP techniques
        """
        # Preprocess texts
        processed_role = self.preprocess_text(role)
        processed_desc = self.preprocess_text(description)
        combined_text = f"{processed_role} {processed_desc}"
        
        # Extract entities
        entities = self.extract_entities(f"{role} {description}")
        
        # Calculate industry similarities
        industry_scores = self.calculate_similarity(combined_text, self.industry_patterns)
        industry = max(industry_scores.items(), key=lambda x: x[1])[0]
        
        # Extract experience level
        experience_level, confidence = self.extract_experience_nlp(description)
        
        return {
            'industry': industry,
            'industry_confidence': max(industry_scores.values()),
            'experience': experience_level,
            'experience_confidence': confidence,
            'entities': entities
        }

def parse_and_classify_jobs(file_path: str, classification_type: str = 'location') -> str:
    """
    Parse and classify job posts with enhanced NLP
    """
    classifier = NLPJobClassifier()
    
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        posts = [post.strip() for post in re.split(r'\n-{3,}\n', content) if post.strip()]
        classified_jobs = defaultdict(list)
        
        for post in posts:
            # Extract basic information
            role = re.search(r'\*Role:\* ([^\n]+)', post)
            company = re.search(r'\*Company:\* ([^\n]+)', post)
            location = re.search(r'\*Location:\* ([^\n]+)', post)
            description = re.search(r'\*Job Description:\* ([^\n]+)', post)
            link = re.search(r'\*Apply Here:\* ([^\n]+)', post)
            
            if not all([role, company, location, description, link]):
                continue
            
            # Get NLP-based classification
            classification = classifier.classify_job(role.group(1), description.group(1))
            
            # Create job entry
            job_entry = {
                'role': role.group(1),
                'company': company.group(1),
                'location': location.group(1),
                'description': description.group(1),
                'link': link.group(1),
                'industry': classification['industry'],
                'experience': classification['experience'],
                'confidence_scores': {
                    'industry': classification['industry_confidence'],
                    'experience': classification['experience_confidence']
                }
            }
            
            # Classify based on user preference
            if classification_type == 'industry':
                key = classification['industry']
            elif classification_type == 'experience':
                key = classification['experience']
            else:  # location
                key = location.group(1)
                
            classified_jobs[key].append(job_entry)
            
        return format_classified_jobs(classified_jobs, classification_type)
    
    except FileNotFoundError:
        return "Error: File not found"
    except Exception as e:
        return f"Error processing file: {str(e)}"

# [Previous format_classified_jobs function remains the same]

# [Previous code remains the same until format_classified_jobs function]

def format_classified_jobs(classified_jobs: Dict[str, List[dict]], classification_type: str) -> str:
    """
    Format classified jobs into WhatsApp-friendly message with confidence scores
    """
    current_date = datetime.now().strftime('%b %d')
    
    formatted_msg = [
        f"🎯 Latest Job Openings by {classification_type.title()}! ({current_date})\n"
    ]
    
    # Sort categories by name
    for category, jobs in sorted(classified_jobs.items()):
        # Add category header
        formatted_msg.append(f"📌 {category.upper()}")
        
        # Sort jobs by confidence score if available
        if classification_type in ['industry', 'experience']:
            jobs.sort(key=lambda x: x['confidence_scores'][classification_type], reverse=True)
        
        for i, job in enumerate(jobs, 1):
            number = f"{i}️⃣"
            
            # Format confidence score if available
            confidence = ""
            if classification_type in ['industry', 'experience']:
                conf_score = job['confidence_scores'][classification_type]
                confidence = f" (Confidence: {conf_score:.2f})"
            
            job_details = [
                f"{number} {job['role']} @ {job['company']}{confidence}"
            ]
            
            # Add relevant details based on classification
            if classification_type != 'location':
                job_details.append(f"- 📍 {job['location']}")
            if classification_type != 'industry':
                job_details.append(f"- 🏢 {job['industry']}")
            if classification_type != 'experience':
                job_details.append(f"- 👥 {job['experience']}")
                
            job_details.append(f"🔗 Link: {job['link']}\n")
            formatted_msg.append("\n".join(job_details))
    
    # Add footer
    formatted_msg.extend([
        "📍 Apply ASAP - Fresh postings!",
        "",
        "#JobAlert #Hiring #Career"
    ])
    
    return "\n".join(formatted_msg)

if __name__ == "__main__":
    # Add installation instructions
    print("First-time setup: Please install required packages:")
    print("pip install scikit-learn spacy nltk numpy")
    print("python -m spacy download en_core_web_sm\n")
    
    file_path = "jobs_output.md"
    
    print("How would you like to classify the jobs?")
    print("1. Location-wise")
    print("2. Industry-wise")
    print("3. Experience-wise")
    
    choice = input("Enter your choice (1-3): ")
    
    classification_map = {
        '1': 'location',
        '2': 'industry',
        '3': 'experience'
    }
    
    if choice in classification_map:
        formatted_message = parse_and_classify_jobs(
            file_path, 
            classification_type=classification_map[choice]
        )
        print("\nFormatted Message:\n")
        print(formatted_message)
    else:
        print("Invalid choice! Please select 1, 2, or 3.")