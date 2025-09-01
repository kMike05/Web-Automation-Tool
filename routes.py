import os
import json
import csv
import zipfile
import io
import threading
from datetime import datetime
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file, Response
import io
from app import app, db
from models import ScrapingJob, ScrapedData
from scraper_simple import scrape_website_simple
from scraper import scrape_website_advanced

# Global Selenium driver for screenshot streaming
selenium_driver = None
@app.route('/selenium_screenshot')
def selenium_screenshot():
    global selenium_driver
    if selenium_driver:
        png = selenium_driver.get_screenshot_as_png()
        return send_file(io.BytesIO(png), mimetype='image/png')
    else:
        return "No active Selenium session", 404

@app.route('/')
def index():
    """Main page with scraping form"""
    return render_template('index.html')

@app.route('/start_scraping', methods=['POST'])
def start_scraping():
    """Start a new scraping job"""
    try:
        # Get form data
        url = request.form.get('url', '').strip()
        if not url:
            flash('Please enter a valid URL', 'error')
            return redirect(url_for('index'))
        
        # Create new job
        job = ScrapingJob(
            url=url,
            auto_scroll=bool(request.form.get('auto_scroll')),
            scroll_speed=request.form.get('scroll_speed', 'medium'),
            scroll_distance=int(request.form.get('scroll_distance', 1000)),
            pause_interval=float(request.form.get('pause_interval', 2.0)),
            max_scrolls=int(request.form.get('max_scrolls', 10)),
            extraction_delay=float(request.form.get('extraction_delay', 2.0)),
            extract_text=bool(request.form.get('extract_text')),
            extract_links=bool(request.form.get('extract_links')),
            extract_images=bool(request.form.get('extract_images')),
            extract_headings=bool(request.form.get('extract_headings'))
        )
        
        db.session.add(job)
        db.session.commit()
        
        # Start scraping in background thread
        thread = threading.Thread(target=run_scraping_job, args=(job.id,))
        thread.daemon = True
        thread.start()
        
        flash('Scraping job started successfully!', 'success')
        return redirect(url_for('view_job_results', job_id=job.id))
        
    except Exception as e:
        app.logger.error(f"Error starting scraping job: {str(e)}")
        flash(f'Error starting scraping job: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/scrape_simple', methods=['POST'])
def scrape_simple():
    """Simple scraping without job tracking"""
    try:
        url = request.form.get('url', '').strip()
        if not url:
            flash('Please enter a valid URL', 'error')
            return redirect(url_for('index'))
        
        # Get scraping settings
        settings = {
            'auto_scroll': bool(request.form.get('auto_scroll')),
            'scroll_speed': request.form.get('scroll_speed', 'medium'),
            'scroll_distance': int(request.form.get('scroll_distance', 1000)),
            'pause_interval': float(request.form.get('pause_interval', 2.0)),
            'max_scrolls': int(request.form.get('max_scrolls', 10)),
            'extraction_delay': float(request.form.get('extraction_delay', 2.0)),
            'extract_text': bool(request.form.get('extract_text')),
            'extract_links': bool(request.form.get('extract_links')),
            'extract_images': bool(request.form.get('extract_images')),
            'extract_headings': bool(request.form.get('extract_headings'))
        }
        
        # Run simple scraping
        data = scrape_website_simple(url, settings)
        
        # Group data by type for display
        data_by_type = {}
        for item in data:
            data_type = item['data_type']
            if data_type not in data_by_type:
                data_by_type[data_type] = []
            data_by_type[data_type].append(item)
        
        return render_template('results_simple.html', url=url, data_by_type=data_by_type)
        
    except Exception as e:
        app.logger.error(f"Error in simple scraping: {str(e)}")
        flash(f'Error during scraping: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/jobs')
def list_jobs():
    """List all scraping jobs"""
    jobs = ScrapingJob.query.order_by(ScrapingJob.created_at.desc()).all()
    return render_template('jobs.html', jobs=jobs)

@app.route('/jobs/<int:job_id>')
def view_job_results(job_id):
    """View results for a specific job"""
    job = ScrapingJob.query.get_or_404(job_id)
    
    # Group scraped data by type
    data_by_type = {}
    for data in job.scraped_data:
        data_type = data.data_type
        if data_type not in data_by_type:
            data_by_type[data_type] = []
        data_by_type[data_type].append(data)
    
    return render_template('results.html', job=job, data_by_type=data_by_type)

@app.route('/jobs/<int:job_id>/delete', methods=['POST'])
def delete_job(job_id):
    """Delete a scraping job and its data"""
    job = ScrapingJob.query.get_or_404(job_id)
    db.session.delete(job)
    db.session.commit()
    flash('Job deleted successfully', 'success')
    return redirect(url_for('list_jobs'))

@app.route('/jobs/<int:job_id>/export')
def export_job_data(job_id):
    """Export job data as JSON"""
    job = ScrapingJob.query.get_or_404(job_id)
    
    # Prepare data for export
    export_data = {
        'job_info': {
            'id': job.id,
            'url': job.url,
            'status': job.status,
            'created_at': job.created_at.isoformat() if job.created_at else None,
            'completed_at': job.completed_at.isoformat() if job.completed_at else None,
            'settings': {
                'auto_scroll': job.auto_scroll,
                'scroll_speed': job.scroll_speed,
                'scroll_distance': job.scroll_distance,
                'pause_interval': job.pause_interval,
                'max_scrolls': job.max_scrolls,
                'extraction_delay': job.extraction_delay,
                'extract_text': job.extract_text,
                'extract_links': job.extract_links,
                'extract_images': job.extract_images,
                'extract_headings': job.extract_headings
            }
        },
        'scraped_data': []
    }
    
    for data in job.scraped_data:
        export_data['scraped_data'].append({
            'data_type': data.data_type,
            'content': data.content,
            'url': data.url,
            'xpath': data.xpath,
            'created_at': data.created_at.isoformat() if data.created_at else None
        })
    
    # Create JSON response
    json_data = json.dumps(export_data, indent=2, ensure_ascii=False)
    
    # Create file-like object
    output = io.StringIO()
    output.write(json_data)
    output.seek(0)
    
    return Response(
        output.getvalue(),
        mimetype='application/json',
        headers={
            'Content-Disposition': f'attachment; filename=scraping_job_{job_id}_data.json'
        }
    )

@app.route('/jobs/<int:job_id>/export_csv')
def export_job_data_csv(job_id):
    """Export job data as CSV"""
    job = ScrapingJob.query.get_or_404(job_id)
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(['Data Type', 'Content', 'URL', 'XPath', 'Created At'])
    
    # Write data rows
    for data in job.scraped_data:
        writer.writerow([
            data.data_type,
            data.content,
            data.url or '',
            data.xpath or '',
            data.created_at.isoformat() if data.created_at else ''
        ])
    
    output.seek(0)
    
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename=scraping_job_{job_id}_data.csv'
        }
    )

@app.route('/download_source')
def download_source():
    """Download complete source code as ZIP"""
    try:
        # Create ZIP file in memory
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add Python files
            python_files = ['app.py', 'main.py', 'routes.py', 'models.py', 'scraper.py', 'scraper_simple.py']
            for file_name in python_files:
                if os.path.exists(file_name):
                    zip_file.write(file_name, file_name)
            
            # Add frontend files
            frontend_dir = 'frontend'
            if os.path.exists(frontend_dir):
                for root, dirs, files in os.walk(frontend_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arc_name = os.path.relpath(file_path, '.')
                        zip_file.write(file_path, arc_name)
            
            # Add static files
            static_dir = 'static'
            if os.path.exists(static_dir):
                for root, dirs, files in os.walk(static_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arc_name = os.path.relpath(file_path, '.')
                        zip_file.write(file_path, arc_name)
            
            # Add README
            readme_content = """# Web Scraper Application

## Installation
1. Install dependencies: pip install flask flask-sqlalchemy selenium beautifulsoup4 trafilatura
2. Run the application: python main.py
3. Open http://localhost:5000

## Features
- Visual web scraping with Selenium
- Auto-scrolling functionality
- Data extraction (text, links, images, headings)
- Export data as JSON/CSV
- Download source code

## Configuration
- Set SESSION_SECRET environment variable for production
- Chrome/Chromium browser required for Selenium
"""
            zip_file.writestr('README.md', readme_content)
        
        zip_buffer.seek(0)
        
        return send_file(
            io.BytesIO(zip_buffer.read()),
            as_attachment=True,
            download_name='web_scraper_source.zip',
            mimetype='application/zip'
        )
        
    except Exception as e:
        app.logger.error(f"Error creating source download: {str(e)}")
        flash(f'Error creating download: {str(e)}', 'error')
        return redirect(url_for('index'))

def run_scraping_job(job_id):
    """Run scraping job in background thread"""
    with app.app_context():
        job = ScrapingJob.query.get(job_id)
        if not job:
            return
        
        try:
            job.status = 'running'
            db.session.commit()
            
            # Prepare settings
            settings = {
                'auto_scroll': job.auto_scroll,
                'scroll_speed': job.scroll_speed,
                'scroll_distance': job.scroll_distance,
                'pause_interval': job.pause_interval,
                'max_scrolls': job.max_scrolls,
                'extraction_delay': job.extraction_delay,
                'extract_text': job.extract_text,
                'extract_links': job.extract_links,
                'extract_images': job.extract_images,
                'extract_headings': job.extract_headings
            }
            
            # Run advanced scraping
            data = scrape_website_advanced(job.url, settings)
            
            # Save scraped data
            for item in data:
                scraped_data = ScrapedData(
                    job_id=job.id,
                    data_type=item['data_type'],
                    content=item.get('content'),
                    url=item.get('url'),
                    xpath=item.get('xpath')
                )
                db.session.add(scraped_data)
            
            job.status = 'completed'
            job.completed_at = datetime.utcnow()
            db.session.commit()
            
        except Exception as e:
            app.logger.error(f"Error in scraping job {job_id}: {str(e)}")
            job.status = 'failed'
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            db.session.commit()

# Add Jinja2 filter for line breaks
@app.template_filter('nl2br')
def nl2br_filter(text):
    """Convert newlines to HTML line breaks"""
    if text:
        return text.replace('\n', '<br>')
    return text
