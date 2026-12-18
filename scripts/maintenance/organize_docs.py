import os
import shutil

docs_dir = r"c:\Users\kesh5\Downloads\projects\phishing\docs"
archive_dir = os.path.join(docs_dir, "_Archive_and_Stubs")
os.makedirs(archive_dir, exist_ok=True)

# Mapping of the most valuable, populated files to a clean 1-20 reading order
file_mapping = {
    # Part 1: Engineering & Architecture
    "00_MASTER_PROJECT_DOCUMENTATION.md": "01_Master_Project_Overview.md",
    "01_PROJECT_ORIGIN.md": "02_Project_Origin.md",
    "04_PROJECT_EVOLUTION.md": "03_Architecture_Evolution.md",
    "05_SYSTEM_ARCHITECTURE.md": "04_Core_System_Architecture.md",
    "09_FRONTEND_COMPLETE.md": "05_Frontend_Implementation.md",
    "10_BACKEND_COMPLETE.md": "06_Backend_Implementation.md",
    "11_DATABASE_COMPLETE.md": "07_Database_Schema.md",
    "18_MACHINE_LEARNING_COMPLETE.md": "08_Machine_Learning_Engine.md",
    "BROWSER_EXTENSION.md": "09_Browser_Extension_Deep_Dive.md",
    "SECURE_SCANNING.md": "10_Security_and_SSRF_Protection.md",
    "62_15_PHASE_HARDENING_HISTORY.md": "11_Production_Hardening_Phases.md",
    "CI_CD.md": "12_DevOps_and_CI_CD.md",
    
    # Part 2: Placement & Interview Preparation
    "70_PLACEMENT_MASTER_GUIDE.md": "13_Placement_Master_Guide.md",
    "71_PROJECT_PITCH.md": "14_Interview_Pitches.md",
    "72_RESUME_PROJECT_DESCRIPTION.md": "15_Resume_Bullet_Points.md",
    "75_INTERVIEW_QA_BACKEND.md": "16_Interview_QA_Backend.md",
    "78_INTERVIEW_QA_CYBERSECURITY.md": "17_Interview_QA_Cybersecurity.md",
    "81_INTERVIEW_QA_PROJECT_SPECIFIC.md": "18_Interview_QA_Project_Decisions.md",
    "86_SCENARIO_BASED_QUESTIONS.md": "19_Interview_QA_Scenarios.md",
    "87_INTERVIEW_CHEAT_SHEET.md": "20_Interview_Cheat_Sheet.md"
}

# Iterate over all files in docs
for filename in os.listdir(docs_dir):
    if filename == "_Archive_and_Stubs":
        continue
    
    old_path = os.path.join(docs_dir, filename)
    if not os.path.isfile(old_path):
        continue
        
    if filename in file_mapping:
        new_name = file_mapping[filename]
        new_path = os.path.join(docs_dir, new_name)
        try:
            os.rename(old_path, new_path)
            print(f"Renamed: {new_name}")
        except Exception as e:
            print(f"Error renaming {filename}: {e}")
    else:
        # Move all stubs and miscellaneous runbooks to the Archive
        try:
            shutil.move(old_path, os.path.join(archive_dir, filename))
        except Exception as e:
            print(f"Error moving {filename}: {e}")

print("Documentation successfully aligned into sequential reading order.")
