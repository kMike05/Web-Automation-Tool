from datetime import datetime
from app import db
from sqlalchemy import DateTime, Text, Integer, String, Boolean

class ScrapingJob(db.Model):
    __tablename__ = 'scraping_jobs'
    
    id = db.Column(Integer, primary_key=True)
    url = db.Column(String(2048), nullable=False)
    status = db.Column(String(20), default='pending')  # pending, running, completed, failed
    created_at = db.Column(DateTime, default=datetime.utcnow)
    completed_at = db.Column(DateTime)
    error_message = db.Column(Text)
    
    # Scraping settings
    auto_scroll = db.Column(Boolean, default=True)
    scroll_speed = db.Column(String(10), default='medium')
    scroll_distance = db.Column(Integer, default=1000)
    pause_interval = db.Column(db.Float, default=2.0)
    max_scrolls = db.Column(Integer, default=10)
    extraction_delay = db.Column(db.Float, default=2.0)
    extract_text = db.Column(Boolean, default=True)
    extract_links = db.Column(Boolean, default=True)
    extract_images = db.Column(Boolean, default=True)
    extract_headings = db.Column(Boolean, default=True)
    
    # Relationships
    scraped_data = db.relationship('ScrapedData', backref='job', cascade='all, delete-orphan')

class ScrapedData(db.Model):
    __tablename__ = 'scraped_data'
    
    id = db.Column(Integer, primary_key=True)
    job_id = db.Column(Integer, db.ForeignKey('scraping_jobs.id'), nullable=False)
    data_type = db.Column(String(50), nullable=False)  # text, link, image, heading_h1, etc.
    content = db.Column(Text)
    url = db.Column(String(2048))
    xpath = db.Column(String(500))
    created_at = db.Column(DateTime, default=datetime.utcnow)
