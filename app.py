import streamlit as st
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from groq import Groq
from pypdf import PdfReader
from dotenv import load_dotenv
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io
import textwrap

# --- PAGE CONFIGURATION ---
st.set_page_config(page_title="AI Career Agent", page_icon="🚀", layout="wide")
st.title("🚀 AI Career Agent")
st.caption("Your AI-powered resume builder, analyzer, and career guidance assistant")

load_dotenv()

# --- UNIFIED SECRETS HANDLER ---
def get_secret(key, subkey=None):
    """
    Get secret from multiple sources (priority order):
    1. Streamlit secrets (for cloud deployment)
    2. Environment variables from .env (for local development)
    """
    try:
        if subkey:
            return st.secrets[key][subkey]
        return st.secrets[key]
    except:
        if subkey:
            env_key = f"{key.upper()}_{subkey.upper()}"
            return os.getenv(env_key)
        return os.getenv(key.upper())

# Load secrets
GROQ_API_KEY = get_secret("GROQ_API_KEY")
SENDER_EMAIL = get_secret("gmail", "sender_email") or os.getenv("SENDER_EMAIL")
APP_PASSWORD = get_secret("gmail", "app_password") or os.getenv("APP_PASSWORD")

# --- API KEY HANDLING ---
api_key = GROQ_API_KEY

if not api_key:
    with st.sidebar:
        st.header("🔐 Configuration")
        api_key = st.text_input("Enter Groq API Key:", type="password")
        if not api_key:
            st.warning("⚠️ Enter Groq API Key to continue.")
            st.info("Get your FREE API key at: https://console.groq.com/keys")
            st.stop()

# --- SETUP AI ---
groq_client = Groq(api_key=api_key)

class GroqLLM:
    def __init__(self, client, model="llama-3.3-70b-versatile"):
        self.client = client
        self.model = model
    
    def invoke(self, prompt):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=4096
        )
        class Response:
            def __init__(self, content):
                self.content = content
        return Response(response.choices[0].message.content)

llm = GroqLLM(groq_client)

# --- HELPER FUNCTIONS ---
def get_pdf_text(uploaded_file):
    """Extract text from uploaded PDF"""
    text = ""
    try:
        reader = PdfReader(uploaded_file)
        for page in reader.pages:
            text += page.extract_text()
    except Exception as e:
        st.error(f"Error reading PDF: {e}")
    return text

def create_formatted_pdf(text_content, title="Document"):
    """Generates a PDF with proper text wrapping and formatting."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    margin = 50
    y_position = height - margin
    
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y_position, title)
    y_position -= 30
    
    c.setFont("Helvetica", 11)
    line_height = 14
    
    paragraphs = text_content.split('\n')
    
    for paragraph in paragraphs:
        wrapped_lines = textwrap.wrap(paragraph, width=90) 
        
        for line in wrapped_lines:
            if y_position < margin:
                c.showPage()
                c.setFont("Helvetica", 11)
                y_position = height - margin
            
            c.drawString(margin, y_position, line)
            y_position -= line_height
        
        y_position -= 5
        
    c.save()
    buffer.seek(0)
    return buffer

def send_results_email(recipient_email, full_name, resume_text, cover_letter_text, career_guidance_text):
    """Send email with resume, cover letter, and career guidance"""
    if not SENDER_EMAIL or not APP_PASSWORD:
        st.error("❌ Email configuration missing in secrets.")
        return False
    
    msg = MIMEMultipart('mixed')
    msg['From'] = SENDER_EMAIL
    msg['To'] = recipient_email
    msg['Subject'] = f"Your AI Career Documents - {full_name}"
    
    # Email body
    email_body = f"""
<html>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px;">
    <h1 style="color: #667eea; text-align: center;">Your AI Career Documents Are Ready! 🎉</h1>
    
    <p>Dear {full_name},</p>
    
    <p>Thank you for using <strong>AI Career Agent</strong>! Your personalized career documents have been generated and are attached to this email.</p>
    
    <div style="background: #f8f9fa; padding: 20px; margin: 20px 0; border-left: 4px solid #667eea; border-radius: 4px;">
        <h2 style="color: #2d3748; margin-top: 0;">📦 What's Included:</h2>
        <ul style="line-height: 1.8;">
            <li><strong>Resume</strong> - ATS-optimized and professionally formatted</li>
            <li><strong>Cover Letter</strong> - Tailored to your target role</li>
            <li><strong>Career Guidance Report</strong> - Comprehensive analysis and recommendations</li>
        </ul>
    </div>
    
    <div style="background: #e6f0ff; padding: 20px; margin: 20px 0; border-radius: 4px;">
        <h3 style="color: #667eea;">💡 Quick Career Insights:</h3>
        <p>{career_guidance_text[:500]}...</p>
        <p><em>See full report in the attached PDF</em></p>
    </div>
    
    <div style="background: #fff3cd; padding: 15px; margin: 20px 0; border-radius: 4px;">
        <h3 style="color: #856404;">🎯 Next Steps:</h3>
        <ol style="line-height: 1.8;">
            <li>Review all attached documents carefully</li>
            <li>Customize your resume for specific job applications</li>
            <li>Follow the career guidance recommendations</li>
            <li>Start applying to recommended roles</li>
        </ol>
    </div>
    
    <hr style="border: 1px solid #ddd; margin: 30px 0;">
    
    <p style="text-align: center; color: #666;">
        <strong>Need more help?</strong><br>
        Visit our platform anytime to regenerate documents or analyze your resume.
    </p>
    
    <p style="text-align: center; color: #888; font-size: 12px; margin-top: 30px;">
        Powered by AI Career Agent | © 2026 All rights reserved.
    </p>
</body>
</html>
    """
    
    msg.attach(MIMEText(email_body, 'html'))
    
    # Attach PDFs
    try:
        # Resume PDF
        resume_pdf = create_formatted_pdf(resume_text, title=f"Resume - {full_name}")
        resume_attachment = MIMEApplication(resume_pdf.read(), _subtype="pdf")
        resume_attachment.add_header('Content-Disposition', 'attachment', filename=f"{full_name}_Resume.pdf")
        msg.attach(resume_attachment)
        
        # Cover Letter PDF
        cover_pdf = create_formatted_pdf(cover_letter_text, title=f"Cover Letter - {full_name}")
        cover_attachment = MIMEApplication(cover_pdf.read(), _subtype="pdf")
        cover_attachment.add_header('Content-Disposition', 'attachment', filename=f"{full_name}_Cover_Letter.pdf")
        msg.attach(cover_attachment)
        
        # Career Guidance PDF
        guidance_pdf = create_formatted_pdf(career_guidance_text, title="Career Guidance Report")
        guidance_attachment = MIMEApplication(guidance_pdf.read(), _subtype="pdf")
        guidance_attachment.add_header('Content-Disposition', 'attachment', filename=f"{full_name}_Career_Guidance.pdf")
        msg.attach(guidance_attachment)
        
        # Send email
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, APP_PASSWORD)
            server.send_message(msg)
        
        return True
    
    except Exception as e:
        st.error(f"Email failed: {e}")
        return False

def send_analysis_email(recipient_email, user_name, analysis_text):
    """Send email with resume analysis"""
    if not SENDER_EMAIL or not APP_PASSWORD:
        st.error("❌ Email configuration missing in secrets.")
        return False
    
    msg = MIMEMultipart('alternative')
    msg['From'] = SENDER_EMAIL
    msg['To'] = recipient_email
    msg['Subject'] = f"Your Resume ATS Analysis - {user_name}"
    
    email_body = f"""
<html>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px;">
    <h1 style="color: #667eea; text-align: center;">Your Resume Analysis is Ready! 📊</h1>
    
    <p>Dear {user_name},</p>
    
    <p>We've completed a comprehensive ATS analysis of your resume. Here are the key findings:</p>
    
    <div style="background: #f8f9fa; padding: 20px; margin: 20px 0; border-left: 4px solid #667eea; border-radius: 4px;">
        <h2 style="color: #2d3748; margin-top: 0;">📋 Analysis Report:</h2>
        <div style="white-space: pre-wrap; line-height: 1.8;">{analysis_text}</div>
    </div>
    
    <div style="background: #d4edda; padding: 15px; margin: 20px 0; border-radius: 4px;">
        <h3 style="color: #155724;">✅ Recommended Actions:</h3>
        <ul style="line-height: 1.8;">
            <li>Implement the suggested improvements</li>
            <li>Optimize for ATS systems</li>
            <li>Add missing keywords from your industry</li>
            <li>Enhance quantifiable achievements</li>
        </ul>
    </div>
    
    <hr style="border: 1px solid #ddd; margin: 30px 0;">
    
    <p style="text-align: center; color: #666;">
        Want to generate a new optimized resume?<br>
        Use our Resume Builder feature!
    </p>
    
    <p style="text-align: center; color: #888; font-size: 12px; margin-top: 30px;">
        Powered by AI Career Agent | © 2026 All rights reserved.
    </p>
</body>
</html>
    """
    
    try:
        msg.attach(MIMEText(email_body, 'html'))
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, APP_PASSWORD)
            server.send_message(msg)
        
        return True
    
    except Exception as e:
        st.error(f"Email failed: {e}")
        return False

# --- SESSION STATE ---
if 'generated_resume' not in st.session_state:
    st.session_state['generated_resume'] = ""
if 'generated_cover_letter' not in st.session_state:
    st.session_state['generated_cover_letter'] = ""
if 'career_guidance' not in st.session_state:
    st.session_state['career_guidance'] = ""
if 'resume_analysis' not in st.session_state:
    st.session_state['resume_analysis'] = ""

# --- MAIN TABS ---
tab1, tab2 = st.tabs(["📝 Build Resume & Cover Letter", "📊 Analyze Existing Resume"])

# --- TAB 1: BUILD RESUME ---
with tab1:
    st.header("📝 Smart Resume & Cover Letter Builder")
    st.caption("Fill in the details below. AI will format them professionally and provide career guidance.")

    with st.form("resume_form"):
        st.subheader("1. Personal Details")
        col1, col2, col3 = st.columns(3)
        with col1:
            full_name = st.text_input("Full Name", placeholder="John Doe")
            phone = st.text_input("Phone Number", placeholder="+1 234 567 890")
        with col2:
            email = st.text_input("Email Address", placeholder="john@example.com")
            location = st.text_input("Current Location", placeholder="New York, USA")
        with col3:
            linkedin = st.text_input("LinkedIn / Portfolio URL")
            target_role = st.text_input("Target Job Role", placeholder="Data Scientist")

        st.subheader("2. Education")
        col_edu1, col_edu2 = st.columns(2)
        with col_edu1:
            degree = st.text_input("Highest Degree", placeholder="B.Sc Computer Science")
        with col_edu2:
            university = st.text_input("University / College", placeholder="MIT")

        st.subheader("3. Professional Details")
        years_exp = st.number_input("Years of Experience", min_value=0, max_value=50, value=0, 
                                    help="Leave as 0 if you're a fresher or don't want to mention")
        skills = st.text_area("Top Skills (comma separated)", 
                             placeholder="Python, SQL, Machine Learning, Tableau...")
        experience = st.text_area("Work Experience", 
                                 placeholder="Describe your roles, companies, and key achievements...", 
                                 height=150)
        
        st.subheader("4. Projects & Certifications")
        projects = st.text_area("Projects", 
                               placeholder="List your key projects with technologies used and outcomes...", 
                               height=100)
        certifications = st.text_area("Certifications", 
                                     placeholder="List your certifications with issuing organization and date...", 
                                     height=100)
        
        st.subheader("5. Email Results")
        send_email_checkbox = st.checkbox("📧 Send results to my email", value=True)

        submitted = st.form_submit_button("✨ Generate Resume, Cover Letter & Career Guidance", 
                                         use_container_width=True)

    if submitted:
        if not full_name or not skills:
            st.warning("⚠️ Please fill in at least Name and Skills to generate documents.")
        elif send_email_checkbox and not email:
            st.warning("⚠️ Please provide your email address to receive results.")
        else:
            with st.spinner("🤖 AI is crafting your professional documents and career guidance..."):
                prompt = f"""
                You are an expert ATS (Applicant Tracking System) Resume Writer with 10+ years of experience.
                
                CANDIDATE DETAILS:
                Name: {full_name}
                Target Role: {target_role}
                Location: {location}
                Contact: {phone} | {email} | {linkedin}
                Education: {degree} from {university}
                Years of Experience: {years_exp}
                Skills: {skills}
                Experience: {experience}
                Projects: {projects}
                Certifications: {certifications}
                
                TASK: Create ONLY a highly optimized, ATS-friendly Resume. Do NOT include any preamble, introduction, or explanation. Start directly with the resume content.
                
                CRITICAL ATS OPTIMIZATION REQUIREMENTS:
                
                0. CONTACT HEADER (MUST BE FIRST):
                   {full_name}
                   {location}
                   {phone} | {email} | {linkedin}
                
                1. STRUCTURE & FORMATTING:
                   - Start with the CONTACT HEADER
                   - Use ONLY these section headers in ALL CAPS: PROFESSIONAL SUMMARY, PROFESSIONAL EXPERIENCE, EDUCATION, TECHNICAL SKILLS, PROJECTS, CERTIFICATIONS
                   - IMPORTANT: PROJECTS and CERTIFICATIONS must be TWO SEPARATE sections
                   - Use simple bullet points (•) only
                   - Keep formatting clean and linear
                
                2. PROFESSIONAL SUMMARY (3-4 lines):
                   {"- Start with '" + target_role + " with " + str(years_exp) + " years of experience'" if years_exp > 0 else "- Start with 'Aspiring " + target_role + "' or '" + target_role + " professional'"}
                   - Include 3-5 key skills
                   - Make it keyword-rich and role-specific
                
                3. PROFESSIONAL EXPERIENCE:
                   - Format: Job Title | Company Name | Duration
                   - Start with strong action verbs (Developed, Implemented, Led, Optimized)
                   - Include quantifiable results and metrics
                   - 3-5 bullet points per role
                
                4. EDUCATION:
                   - Format: Degree | University | Graduation Year
                   - Include relevant coursework if applicable
                
                5. TECHNICAL SKILLS:
                   - Organize by categories (Programming Languages, Frameworks, Tools, Databases)
                   - List skills exactly as provided
                   - Use commas to separate
                
                6. PROJECTS (SEPARATE SECTION):
                   - List each project with: Project Name | Technologies Used | Brief Description
                   - Include links if available (GitHub, portfolio)
                   - Highlight measurable outcomes
                
                7. CERTIFICATIONS (SEPARATE SECTION):
                   - List each certification with: Certification Name | Issuing Organization | Date
                   - Include relevant professional certifications only
                
                OUTPUT: Start directly with the resume. No introduction, no preamble. Just the resume content starting with the contact header.
                
                ###SPLIT###
                
                TASK: Create ONLY a compelling Cover Letter. Do NOT include any preamble or introduction. Start directly with the cover letter.
                
                COVER LETTER REQUIREMENTS:
                
                1. HEADER:
                   Cover Letter for {target_role}
                   {full_name}
                   {email}
                   {phone}
                   {location}
                   
                   [Current Date]
                   
                   Dear Hiring Manager,
                
                2. OPENING PARAGRAPH:
                   - State the specific role: {target_role}
                   - Brief compelling hook about qualifications
                   - Show enthusiasm for the role
                
                3. BODY PARAGRAPHS (2-3 paragraphs):
                   - Highlight 2-3 key achievements with quantifiable results
                   - Explain how skills match the {target_role} requirements
                   - Use specific examples with metrics and impact
                   - Connect background to the value you'll bring
                
                4. CLOSING PARAGRAPH:
                   - Reiterate enthusiasm and fit for the role
                   - Call to action (request interview/meeting)
                   - Thank them for consideration
                
                5. SIGN-OFF:
                   Sincerely,
                   {full_name}
                
                OUTPUT: Start directly with the cover letter header. No introduction, no preamble. Just the cover letter content.
                """
                
                try:
                    full_response = llm.invoke(prompt).content
                    
                    # Split the response into two parts using ###SPLIT###
                    if "###SPLIT###" in full_response:
                        parts = full_response.split("###SPLIT###")
                        resume_part = parts[0].strip()
                        cover_part = parts[1].strip() if len(parts) > 1 else "Cover Letter generation failed."
                    else:
                        # If no split marker, try to detect where resume ends and cover letter begins
                        # Look for common cover letter indicators
                        cover_indicators = ["Cover Letter for {target_role}"]
                        resume_part = full_response
                        cover_part = "Cover Letter generation failed. Please try again."
                        
                        for indicator in cover_indicators:
                            if indicator in full_response:
                                split_index = full_response.index(indicator)
                                resume_part = full_response[:split_index].strip()
                                cover_part = full_response[split_index:].strip()
                                break
                    
                    # Remove any preambles from resume
                    preambles_to_remove = [
                        "Here's a highly optimized, ATS-friendly Resume",
                        "Here is a highly optimized, ATS-friendly Resume",
                        "Here's the ATS-friendly Resume",
                        "Here is the ATS-friendly Resume",
                        f"for {full_name}",
                        "RESUME:",
                        "Resume:"
                    ]
                    
                    for preamble in preambles_to_remove:
                        if preamble.lower() in resume_part.lower():
                            # Find and remove the preamble line
                            lines = resume_part.split('\n')
                            resume_part = '\n'.join([line for line in lines if preamble.lower() not in line.lower()])
                    
                    # Remove any preambles from cover letter
                    cover_preambles = [
                        "Here's a compelling Cover Letter",
                        "Here is a compelling Cover Letter",
                        "COVER LETTER:",
                        "Cover Letter:"
                    ]
                    
                    for preamble in cover_preambles:
                        if preamble.lower() in cover_part.lower():
                            lines = cover_part.split('\n')
                            cover_part = '\n'.join([line for line in lines if preamble.lower() not in line.lower()])
                    
                    # Clean up extra blank lines at the start
                    resume_part = resume_part.strip()
                    cover_part = cover_part.strip()
                    
                    st.session_state['generated_resume'] = resume_part
                    st.session_state['generated_cover_letter'] = cover_part
                    
                    # Generate Career Guidance
                    guidance_prompt = f"""
                    You are a professional career counselor with expertise in career development.
                    
                    Based on this candidate's profile, provide comprehensive career guidance:
                    
                    PROFILE:
                    Name: {full_name}
                    Target Role: {target_role}
                    Years of Experience: {years_exp}
                    Skills: {skills}
                    Experience: {experience}
                    Education: {degree} from {university}
                    Projects: {projects}
                    Certifications: {certifications}
                    
                    Provide analysis covering:
                    
                    1. CAREER STRENGTHS (3-5 points)
                       - Strongest skills and qualifications
                       - Competitive advantages
                    
                    2. AREAS FOR IMPROVEMENT (3-5 points)
                       - Skills to develop
                       - Gaps to fill
                       - Specific resources or certifications
                    
                    3. BEST-SUITED JOB ROLES (Top 5)
                       - Specific job titles
                       - Why each role is a good fit
                       - Immediate and growth positions
                    
                    4. CAREER PATH RECOMMENDATIONS
                       - Short-term goals (6-12 months)
                       - Long-term goals (2-5 years)
                       - Specific actions
                    
                    5. INDUSTRY INSIGHTS
                       - Market demand for skills
                       - Emerging trends
                       - Salary expectations
                    
                    Format clearly with headers and bullet points. Be specific and actionable.
                    """
                    
                    career_guidance = llm.invoke(guidance_prompt).content
                    st.session_state['career_guidance'] = career_guidance
                    
                    st.success("✅ Documents and Career Guidance Generated Successfully!")
                    
                    # Send email if requested
                    if send_email_checkbox and email:
                        with st.spinner("📧 Sending results to your email..."):
                            if send_results_email(email, full_name, resume_part, cover_part, career_guidance):
                                st.success(f"✅ Results sent to {email}!")
                                st.balloons()
                            else:
                                st.warning("⚠️ Email sending failed, but you can still download the documents below.")
                    else:
                        st.balloons()
                    
                except Exception as e:
                    st.error(f"Error generating documents: {e}")

    # Display results
    if st.session_state['generated_resume']:
        st.markdown("---")
        st.header("📄 Your Professional Documents")
        
        col_res, col_cov = st.columns(2)
        
        with col_res:
            st.subheader("📝 Resume")
            st.text_area("Resume Content", 
                        value=st.session_state['generated_resume'], 
                        height=400, 
                        key="resume_display")
            
            pdf_resume = create_formatted_pdf(st.session_state['generated_resume'], 
                                             title=f"Resume - {full_name if 'full_name' in locals() else 'Candidate'}")
            st.download_button(
                label="📥 Download Resume PDF",
                data=pdf_resume,
                file_name=f"{full_name if 'full_name' in locals() else 'Resume'}_Resume.pdf",
                mime="application/pdf",
                use_container_width=True
            )

        with col_cov:
            st.subheader("✉️ Cover Letter")
            st.text_area("Cover Letter Content", 
                        value=st.session_state['generated_cover_letter'], 
                        height=400, 
                        key="cover_display")
            
            pdf_cover = create_formatted_pdf(st.session_state['generated_cover_letter'], 
                                            title=f"Cover Letter - {full_name if 'full_name' in locals() else 'Candidate'}")
            st.download_button(
                label="📥 Download Cover Letter PDF",
                data=pdf_cover,
                file_name=f"{full_name if 'full_name' in locals() else 'Cover_Letter'}_Cover_Letter.pdf",
                mime="application/pdf",
                use_container_width=True
            )
        
        st.markdown("---")
        st.header("🎯 AI Career Guidance & Analysis")
        
        if st.session_state['career_guidance']:
            st.markdown(st.session_state['career_guidance'])
            
            st.markdown("### 💾 Save Your Career Guidance")
            pdf_guidance = create_formatted_pdf(st.session_state['career_guidance'], 
                                               title="Career Guidance Report")
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                st.download_button(
                    label="📥 Download Career Guidance PDF",
                    data=pdf_guidance,
                    file_name=f"{full_name if 'full_name' in locals() else 'Career'}_Career_Guidance.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )

# --- TAB 2: ANALYZE RESUME ---
with tab2:
    st.header("📊 Resume ATS Analysis")
    st.caption("Upload your existing resume to get detailed ATS compatibility analysis and improvement suggestions.")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        uploaded_resume = st.file_uploader("Upload Your Resume (PDF)", type="pdf", key="resume_upload")
    
    with col2:
        st.info("📋 **What you'll get:**\n\n✅ ATS Score\n✅ Strengths\n✅ Weaknesses\n✅ Improvement Tips")
    
    analysis_email = st.text_input("📧 Email address (to receive analysis)", placeholder="your@email.com")
    
    analyze_button = st.button("🔍 Analyze Resume", type="primary", use_container_width=True)
    
    if analyze_button:
        if not uploaded_resume:
            st.warning("⚠️ Please upload a resume to analyze.")
        else:
            with st.spinner("🤖 Analyzing your resume for ATS compatibility..."):
                resume_text = get_pdf_text(uploaded_resume)
                
                if not resume_text:
                    st.error("❌ Could not extract text from PDF. Please ensure it's a text-based PDF.")
                else:
                    analysis_prompt = f"""
                    You are an expert ATS (Applicant Tracking System) analyst and resume reviewer.
                    
                    Analyze this resume for ATS compatibility and provide detailed feedback:
                    
                    RESUME CONTENT:
                    {resume_text}
                    
                    Provide a comprehensive analysis covering:
                    
                    1. ATS COMPATIBILITY SCORE (0-100)
                       - Overall score with explanation
                       - Pass/Fail likelihood for ATS systems
                    
                    2. FORMATTING ANALYSIS
                       - What's good about the formatting
                       - Formatting issues that may cause ATS problems
                       - Specific fixes needed
                    
                    3. CONTENT STRENGTHS (3-5 points)
                       - Strong keywords present
                       - Good sections or achievements
                       - Effective use of metrics
                    
                    4. CONTENT WEAKNESSES (3-5 points)
                       - Missing keywords
                       - Vague descriptions
                       - Lack of quantification
                    
                    5. KEYWORD OPTIMIZATION
                       - Important keywords that should be added
                       - Industry-specific terms missing
                       - Action verbs to include
                    
                    6. SPECIFIC IMPROVEMENTS (Prioritized list)
                       - Critical changes (must do)
                       - Important changes (should do)
                       - Optional enhancements (nice to have)
                    
                    7. SECTION-BY-SECTION FEEDBACK
                       - Professional Summary
                       - Work Experience
                       - Skills
                       - Education
                       - Additional sections
                    
                    8. OVERALL RECOMMENDATION
                       - Is the resume ready to submit?
                       - Estimated time to improve
                       - Next steps
                    
                    Be specific, actionable, and encouraging. Format with clear headers and bullet points.
                    """
                    
                    try:
                        analysis = llm.invoke(analysis_prompt).content
                        st.session_state['resume_analysis'] = analysis
                        
                        st.success("✅ Analysis Complete!")
                        
                        # Send email if provided
                        if analysis_email:
                            with st.spinner("📧 Sending analysis to your email..."):
                                user_name = "User"  # Extract from resume if possible
                                if send_analysis_email(analysis_email, user_name, analysis):
                                    st.success(f"✅ Analysis sent to {analysis_email}!")
                        
                    except Exception as e:
                        st.error(f"Error analyzing resume: {e}")
    
    # Display analysis
    if st.session_state['resume_analysis']:
        st.markdown("---")
        st.header("📊 Resume Analysis Results")
        st.markdown(st.session_state['resume_analysis'])
        
        # Download analysis
        st.markdown("### 💾 Save Your Analysis")
        pdf_analysis = create_formatted_pdf(st.session_state['resume_analysis'], 
                                           title="Resume ATS Analysis Report")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            st.download_button(
                label="📥 Download Analysis PDF",
                data=pdf_analysis,
                file_name="Resume_ATS_Analysis.pdf",
                mime="application/pdf",
                use_container_width=True
            )

# --- SIDEBAR ---
with st.sidebar:
    st.header("ℹ️ About")
    st.info("""
    **AI Career Agent** helps you:
    
    ✅ Create ATS-optimized resumes
    ✅ Generate compelling cover letters
    ✅ Analyze existing resumes
    ✅ Get personalized career guidance
    ✅ Receive results via email
    
    
    """)
    
    st.header("📊 Features")
    st.success("""
    🎯 **ATS Analysis**
    
    📝 **Professional Writing**
    
    📧 **Email Delivery**
    
    💼 **Career Guidance**
    
    📥 **PDF Export**
    """)
    
    st.header("🔒 Privacy")
    st.warning("""
    Your data is processed securely.
    Emails are sent only if you opt-in.
    """)

# --- FOOTER ---
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 20px;'>
    <p>Made with ❤️ by AI Career Agent</p>
    <p style='font-size: 12px;'>© 2026 AI Career Agent. All rights reserved.</p>
</div>
""", unsafe_allow_html=True)