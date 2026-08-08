"""
Quick start guide for the application
"""

import os
import sys
import subprocess
from pathlib import Path

def run_command(cmd, description):
    """Run a shell command."""
    print(f"\n{'='*60}")
    print(f"→ {description}")
    print(f"{'='*60}")
    result = subprocess.run(cmd, shell=True)
    return result.returncode == 0

def main():
    print("\n" + "="*60)
    print("EMOTION-AWARE PSYCHOLOGICAL FIRST AID")
    print("Quick Start Setup")
    print("="*60)
    
    # Check Python
    print("\n✓ Checking Python...")
    os.system("python3 --version")
    
    # Create virtual environment
    if not Path("venv").exists():
        if run_command("python3 -m venv venv", "Creating virtual environment"):
            print("✓ Virtual environment created")
        else:
            print("✗ Failed to create virtual environment")
            return 1
    
    # Activate and install
    activate_cmd = "source venv/bin/activate" if sys.platform != "win32" else "venv\\Scripts\\activate.bat"
    
    if run_command(f"{activate_cmd} && pip install -r backend/requirements.txt", 
                   "Installing dependencies"):
        print("✓ Dependencies installed")
    else:
        print("✗ Failed to install dependencies")
        return 1
    
    # Setup database
    if run_command(f"{activate_cmd} && python3 backend/database.py",
                   "Setting up database"):
        print("✓ Database initialized")
    else:
        print("✗ Failed to initialize database")
        return 1
    
    # Ask about training
    print("\n" + "="*60)
    response = input("Train models now? (y/n): ").lower()
    
    if response == 'y':
        if run_command(f"{activate_cmd} && python3 backend/train.py --all --epochs 3",
                       "Training models"):
            print("✓ Models trained successfully")
        else:
            print("✗ Model training failed (but you can train later)")
    else:
        print("⚠ Remember to train models before using the application:")
        print("  python3 backend/train.py --all")
    
    # Summary
    print("\n" + "="*60)
    print("SETUP COMPLETE!")
    print("="*60)
    print("\n📋 Next steps:\n")
    print("1. Start backend server:")
    print("   cd backend")
    print("   python3 -m uvicorn main:app --reload")
    print("\n2. In another terminal, serve frontend:")
    print("   python3 -m http.server 8080 --directory frontend")
    print("\n3. Open browser:")
    print("   Backend API: http://localhost:8000")
    print("   Frontend: http://localhost:8080")
    print("   API Docs: http://localhost:8000/docs")
    print("\n4. Test models:")
    print("   python3 inference.py test-classifier")
    print("   python3 inference.py test-chatbot")
    print("\n" + "="*60)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
