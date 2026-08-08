#!/bin/bash

# Setup and run Emotion-Aware Psychological First Aid Application

echo "======================================"
echo "Emotion-Aware Psychological First Aid"
echo "======================================"
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python version: $python_version"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install requirements
echo "Installing dependencies..."
echo "This may take a few minutes..."
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r backend/requirements.txt

# Check if installation was successful
if [ $? -ne 0 ]; then
    echo "❌ Error: Failed to install dependencies"
    exit 1
fi

echo "✓ Dependencies installed successfully"

# Create models directory
mkdir -p backend/models

# Database setup
echo ""
echo "Setting up database..."
./venv/bin/python3 backend/database.py

if [ $? -ne 0 ]; then
    echo "❌ Error: Failed to setup database"
    exit 1
fi

echo "✓ Database setup complete"

# Note about model training
echo ""
echo "======================================"
echo "Model Training"
echo "======================================"
echo ""
echo "⚠️  Models need to be trained before using the application."
echo "   Please run the training/Model_Training.ipynb notebook to train models."
echo "   After training, copy the models to backend/models/ directory."
echo ""
echo "   Models required:"
echo "   - backend/models/classifier (Emotion Classifier)"
echo "   - backend/models/chatbot (PFA Chatbot)"
echo ""

# Start both servers
echo ""
echo "======================================"
echo "Starting Servers"
echo "======================================"
echo ""

# Start backend in background
echo "🚀 Starting Backend Server..."
cd backend
../venv/bin/python3 -m uvicorn main:app --host localhost --port 8000 --reload &
BACKEND_PID=$!
cd ..

# Wait for backend to start
echo "⏳ Waiting for backend to initialize..."
sleep 3

# Check if backend is running
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo "❌ Error: Backend failed to start"
    exit 1
fi

echo "✅ Backend API: http://localhost:8000"
echo "✅ API Documentation: http://localhost:8000/docs"
echo ""

# Start frontend
echo "🚀 Starting Frontend Server..."
cd frontend
bash start-server.sh &
FRONTEND_PID=$!
cd ..

# Wait for frontend to start
sleep 2

# Check if frontend is running
if ! kill -0 $FRONTEND_PID 2>/dev/null; then
    echo "❌ Error: Frontend failed to start"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

echo ""
echo "╔════════════════════════════════════════╗"
echo "║     🎉 All Servers Running! 🎉        ║"
echo "╚════════════════════════════════════════╝"
echo ""
echo "📱 Access the application:"
echo "   🌐 Frontend:  http://localhost:3000"
echo "   🔧 Backend:   http://localhost:8000"
echo "   📚 API Docs:  http://localhost:8000/docs"
echo ""
echo "💡 Press Ctrl+C to stop all servers"
echo ""

# Trap Ctrl+C and kill both processes
trap 'echo ""; echo "Stopping servers..."; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0' INT

# Keep the script running
wait
