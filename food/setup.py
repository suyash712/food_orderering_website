import os
import random
import string
import subprocess
import sys
from pathlib import Path

def generate_secret_key(length=50):
    """Generate a Django secret key"""
    chars = string.ascii_letters + string.digits + '!@#$%^&*(-_=+)'
    return ''.join(random.choice(chars) for _ in range(length))

def setup_environment():
    """Setup the environment for the project"""
    print("Setting up the Food Order System environment...")
    
    # Check if .env file exists
    env_file = Path('.env')
    env_example = Path('.env.example')
    
    if not env_file.exists() and env_example.exists():
        print("Creating .env file from template...")
        with open(env_example, 'r') as f:
            env_content = f.read()
        
        # Replace the secret key placeholder
        env_content = env_content.replace('your-secret-key-here', generate_secret_key())
        
        with open(env_file, 'w') as f:
            f.write(env_content)
        
        print("Created .env file. Please edit it to add your API keys.")
    
    # Create necessary directories
    os.makedirs('static', exist_ok=True)
    os.makedirs('templates/order', exist_ok=True)
    
    # Install dependencies
    print("Installing dependencies...")
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])
    
    # Run migrations
    print("Running database migrations...")
    subprocess.run([sys.executable, 'manage.py', 'makemigrations'])
    subprocess.run([sys.executable, 'manage.py', 'migrate'])
    
    # Create superuser
    print("\nWould you like to create a superuser account? (y/n)")
    if input().lower() == 'y':
        subprocess.run([sys.executable, 'manage.py', 'createsuperuser'])
    
    print("\nSetup complete! You can now run the server with:")
    print("python manage.py runserver")
    print("\nMake sure to configure your Twilio webhook URL to point to:")
    print("https://your-domain.com/webhook/twilio/")

if __name__ == '__main__':
    setup_environment()