/**
 * Frontend JavaScript for Emotion-Aware Psychological First Aid Chatbot
 * Handles UI interactions, API communication, and chat management
 */

// Configuration
const API_BASE_URL = 'http://localhost:8000/api';
const USER_ID = localStorage.getItem('userId') || null;
let SESSION_ID = localStorage.getItem('sessionId') || null;
let messageCount = 0;
let distressScores = [];
let emotionCounts = { joy: 0, sadness: 0, anger: 0, fear: 0, neutral: 0 };
let sessionStartTime = Date.now();

// DOM Elements - will be initialized after DOM loads
let chatMessages, messageInput, chatForm, assessmentBtn, resourcesBtn, resetBtn;
let assessmentModal, resourcesModal, assessmentForm, loadingIndicator;
let emotionAnalysis, sessionStats;

// Speech Recognition Setup
let recognition = null;
let isListening = false;

if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-US';
    
    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        const messageInput = document.getElementById('messageInput');
        if (messageInput) {
            messageInput.value = transcript;
            messageInput.focus();
        }
    };
    
    recognition.onerror = (event) => {
        console.error('Speech recognition error:', event.error);
        stopListening();
        if (event.error === 'no-speech') {
            alert('No speech detected. Please try again.');
        } else if (event.error === 'not-allowed') {
            alert('Microphone access denied. Please allow microphone access in your browser settings.');
        }
    };
    
    recognition.onend = () => {
        stopListening();
    };
}

// ==================== Initialization ====================

document.addEventListener('DOMContentLoaded', () => {
    const path = window.location.pathname;

    if (path.endsWith('chat.html')) {
        initializeChatPage();
        setupModalCloseHandlers();
    } else if (path.endsWith('signup.html')) {
        const signupForm = document.getElementById('signup-form');
        signupForm.addEventListener('submit', handleSignup);
    } else if (path.endsWith('signin.html')) {
        const signinForm = document.getElementById('signin-form');
        signinForm.addEventListener('submit', handleSignin);
    }
});

async function handleSignup(e) {
    e.preventDefault();
    const form = e.target;
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());

    // Validate password length (bcrypt has 72 byte limit)
    if (data.password && data.password.length > 72) {
        alert('Password is too long. Please use a password with 72 characters or less.');
        return;
    }

    try {
        const response = await fetch(`${API_BASE_URL}/users/signup`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
        });

        if (response.ok) {
            const result = await response.json();
            localStorage.setItem('accessToken', result.access_token);
            window.location.href = 'chat.html';
        } else {
            const error = await response.json();
            alert(`Signup failed: ${error.detail}`);
        }
    } catch (error) {
        console.error('Signup error:', error);
        alert('An error occurred during signup.');
    }
}

async function handleSignin(e) {
    e.preventDefault();
    const form = e.target;
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());

    try {
        const response = await fetch(`${API_BASE_URL}/token`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
        });

        if (response.ok) {
            const result = await response.json();
            localStorage.setItem('accessToken', result.access_token);
            window.location.href = 'chat.html';
        } else {
            const error = await response.json();
            alert(`Sign in failed: ${error.detail}`);
        }
    } catch (error) {
        console.error('Signin error:', error);
        alert('An error occurred during sign in.');
    }
}


function initializeChatPage() {
    console.log('Initializing chat application...');
    
    // Initialize DOM elements
    chatMessages = document.getElementById('chatMessages');
    messageInput = document.getElementById('messageInput');
    chatForm = document.getElementById('chatForm');
    assessmentBtn = document.getElementById('assessmentBtn');
    resourcesBtn = document.getElementById('resourcesBtn');
    resetBtn = document.getElementById('resetBtn');
    assessmentModal = document.getElementById('assessmentModal');
    resourcesModal = document.getElementById('resourcesModal');
    assessmentForm = document.getElementById('assessmentForm');
    loadingIndicator = document.getElementById('loadingIndicator');
    emotionAnalysis = document.getElementById('emotionAnalysis');
    sessionStats = document.getElementById('sessionStats');
    
    // Check API health
    checkHealthStatus();
    
    // Load user sessions
    loadUserSessions();
    
    // Setup event listeners
    chatForm.addEventListener('submit', handleSendMessage);
    
    if (assessmentBtn) {
        assessmentBtn.addEventListener('click', openAssessmentModal);
    }

    if (resourcesBtn) {
        resourcesBtn.addEventListener('click', openResourcesModal);
    }

    if (resetBtn) {
        resetBtn.addEventListener('click', resetChat);
    }
    
    // Setup voice input button
    const voiceBtn = document.getElementById('voiceBtn');
    if (voiceBtn) {
        voiceBtn.addEventListener('click', toggleVoiceInput);
    }
    
    // Tab switching
    const tabBtns = document.querySelectorAll('.tab-btn');
    tabBtns.forEach(btn => {
        btn.addEventListener('click', switchTab);
    });
    
    // Sidebar buttons
    const newChatBtn = document.querySelector('.new-chat-btn');
    if (newChatBtn) {
        newChatBtn.addEventListener('click', resetChat);
    }
    
    const logoutBtn = document.querySelector('.logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', handleLogout);
    }
    
    // Quick action buttons
    const quickBtns = document.querySelectorAll('.quick-btn');
    quickBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            if (messageInput) {
                messageInput.value = e.target.textContent.trim();
                messageInput.focus();
            }
        });
    });
    
    // Range input listeners for assessment form
    setupAssessmentForm();
    
    // Focus on input
    if (messageInput) {
        messageInput.focus();
    }
}

function setupModalCloseHandlers() {
    // Modal Close Buttons (both .close and .modal-close)
    document.querySelectorAll('.close, .modal-close').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const modal = e.target.closest('.modal');
            if (modal) {
                modal.classList.remove('active');
            }
        });
    });

    // Click outside modal to close
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) {
            e.target.classList.remove('active');
        }
    });
}

// ==================== Health Check ====================

async function checkHealthStatus() {
    try {
        const response = await fetch(`${API_BASE_URL.replace('/api', '')}/health`);
        const data = await response.json();
        console.log('API Health:', data);
        
        if (!data.models.pfa_chatbot) {
            showNotification(
                'Chatbot not available. Please check GEMINI_API_KEY in .env file.',
                'error'
            );
        } else if (data.chatbot_type === 'gemini') {
            console.log('✓ Gemini AI chatbot ready');
            if (!data.models.emotion_classifier) {
                console.log('ℹ Using basic emotion detection (classifier not trained)');
            }
        }
    } catch (error) {
        console.error('Health check failed:', error);
        showNotification(
            'Failed to connect to API. Make sure the backend is running on http://localhost:8000',
            'error'
        );
    }
}

// ==================== Sessions Management ====================

async function loadUserSessions() {
    try {
        const token = localStorage.getItem('accessToken');
        if (!token) return;
        
        const response = await fetch(`${API_BASE_URL}/sessions`, {
            headers: {
                'Authorization': `Bearer ${token}`
            }
        });
        
        if (response.ok) {
            const data = await response.json();
            displaySessions(data.sessions);
        }
    } catch (error) {
        console.error('Error loading sessions:', error);
    }
}

function displaySessions(sessions) {
    const sessionsList = document.getElementById('sessionsList');
    if (!sessionsList) return;
    
    // Keep current session at top
    const currentSession = sessionsList.querySelector('[data-session="current"]');
    sessionsList.innerHTML = '';
    if (currentSession) {
        sessionsList.appendChild(currentSession);
    }
    
    // Add recent sessions
    sessions.slice(0, 10).forEach(session => {
        const sessionItem = document.createElement('div');
        sessionItem.className = 'chat-session-item';
        sessionItem.dataset.sessionId = session.session_id;
        
        const date = new Date(session.started_at);
        const dateStr = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        const timeStr = date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
        
        sessionItem.innerHTML = `
            <i class="fas fa-clock"></i>
            <div>
                <div style="font-size: 0.875rem;">${dateStr} ${timeStr}</div>
                <div style="font-size: 0.75rem; color: #9ca3af;">${session.total_messages || 0} messages</div>
            </div>
        `;
        
        sessionItem.addEventListener('click', () => loadSession(session.session_id));
        sessionsList.appendChild(sessionItem);
    });
}

async function loadSession(sessionId) {
    try {
        const token = localStorage.getItem('accessToken');
        if (!token) return;
        
        const response = await fetch(`${API_BASE_URL}/session-history/${sessionId}`, {
            headers: {
                'Authorization': `Bearer ${token}`
            }
        });
        
        if (response.ok) {
            const data = await response.json();
            displaySessionMessages(data.messages);
        }
    } catch (error) {
        console.error('Error loading session:', error);
    }
}

function displaySessionMessages(messages) {
    const chatMessages = document.getElementById('chatMessages');
    if (!chatMessages) return;
    
    chatMessages.innerHTML = '';
    
    messages.forEach(msg => {
        addMessageToChat(msg.user_message, 'user');
        addMessageToChat(msg.assistant_response, 'assistant', {
            emotion: msg.emotion_detected,
            distress: msg.distress_score > 0.5,
            score: msg.distress_score
        });
    });
}

// ==================== User Management ====================

function initializeSession() {
    if (!SESSION_ID) {
        SESSION_ID = generateUUID();
        localStorage.setItem('sessionId', SESSION_ID);
    }
    
    // Try to load existing user or create new one
    if (!USER_ID) {
        createGuestUser();
    }
}

function generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        const r = Math.random() * 16 | 0;
        const v = c === 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

async function createGuestUser() {
    try {
        const response = await fetch(`${API_BASE_URL}/users`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                username: `guest_${Date.now()}`,
                email: `guest_${Date.now()}@example.com`,
                full_name: 'Guest User',
            }),
        });
        
        if (response.ok) {
            const user = await response.json();
            localStorage.setItem('userId', user.id);
        }
    } catch (error) {
        console.error('Error creating guest user:', error);
    }
}

// ==================== Chat Functions ====================

async function handleSendMessage(e) {
    e.preventDefault();
    
    const message = messageInput.value.trim();
    if (!message) return;
    
    // Clear input
    messageInput.value = '';
    messageInput.focus();
    
    // Add user message to chat
    addMessageToChat(message, 'user');
    
    // Show loading
    showLoading(true);
    
    try {
        const token = localStorage.getItem('accessToken');
        if (!token) {
            throw new Error('Not authenticated. Please login again.');
        }
        
        // Send message to API
        const response = await fetch(`${API_BASE_URL}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
            },
            body: JSON.stringify({
                message: message,
                user_id: USER_ID,
            }),
        });
        
        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem('accessToken');
                window.location.href = 'signin.html';
                return;
            }
            throw new Error(`API error: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Add assistant response
        addMessageToChat(data.response, 'assistant', {
            emotion: data.emotion_label,
            distress: data.distress_detected,
            score: data.distress_score,
        });
        
        // Update emotion analysis
        updateEmotionAnalysis(data);
        
        // Update stats
        updateSessionStats(data);
        
        // Store distress score and track emotions
        distressScores.push(data.distress_score);
        
        // Track emotion for dashboard
        const emotion = data.emotion_label.toLowerCase();
        if (emotionCounts.hasOwnProperty(emotion)) {
            emotionCounts[emotion]++;
        } else {
            emotionCounts.neutral++;
        }
        
        messageCount++;
        
    } catch (error) {
        console.error('Error sending message:', error);
        addMessageToChat(
            'Sorry, I encountered an error processing your message. Please try again.',
            'assistant',
            { error: true }
        );
    } finally {
        showLoading(false);
    }
}

function addMessageToChat(text, sender, metadata = {}) {
    const chatMessages = document.getElementById('chatMessages');
    if (!chatMessages) return; // Skip if element doesn't exist
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    
    // Render markdown for assistant messages, plain text for user
    const formattedText = sender === 'assistant' && typeof marked !== 'undefined' 
        ? marked.parse(text) 
        : escapeHtml(text);
    
    let content = `<div class="message-content">${formattedText}`;
    
    if (metadata.emotion) {
        const badgeClass = metadata.distress ? 'distressed' : 'calm';
        content += `<div class="emotion-badge ${badgeClass}">${metadata.emotion} (${(metadata.score * 100).toFixed(0)}%)</div>`;
    }
    
    content += '</div>';
    messageDiv.innerHTML = content;
    
    // Add to chat
    chatMessages.appendChild(messageDiv);
    
    // Scroll to bottom
    setTimeout(() => {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }, 0);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ==================== Voice Input Functions ====================

function toggleVoiceInput() {
    if (!recognition) {
        alert('Speech recognition is not supported in your browser. Please use Chrome, Edge, or Safari.');
        return;
    }
    
    if (isListening) {
        stopListening();
    } else {
        startListening();
    }
}

function startListening() {
    if (!recognition) return;
    
    // Request microphone permission explicitly
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({ audio: true })
            .then(() => {
                try {
                    recognition.start();
                    isListening = true;
                    
                    // Update UI
                    const voiceBtn = document.getElementById('voiceBtn');
                    const voiceStatus = document.getElementById('voiceStatus');
                    
                    if (voiceBtn) {
                        voiceBtn.classList.add('listening');
                        voiceBtn.innerHTML = '<i class="fas fa-stop"></i>';
                    }
                    
                    if (voiceStatus) {
                        voiceStatus.classList.remove('hidden');
                    }
                } catch (error) {
                    console.error('Error starting speech recognition:', error);
                    stopListening();
                }
            })
            .catch((error) => {
                console.error('Microphone permission denied:', error);
                alert('Please allow microphone access to use voice input. Check your browser settings and try again.');
            });
    } else {
        // Fallback: try to start recognition directly
        try {
            recognition.start();
            isListening = true;
            
            // Update UI
            const voiceBtn = document.getElementById('voiceBtn');
            const voiceStatus = document.getElementById('voiceStatus');
            
            if (voiceBtn) {
                voiceBtn.classList.add('listening');
                voiceBtn.innerHTML = '<i class="fas fa-stop"></i>';
            }
            
            if (voiceStatus) {
                voiceStatus.classList.remove('hidden');
            }
        } catch (error) {
            console.error('Error starting speech recognition:', error);
            stopListening();
        }
    }
}

function stopListening() {
    if (!recognition) return;
    
    try {
        recognition.stop();
    } catch (error) {
        console.error('Error stopping speech recognition:', error);
    }
    
    isListening = false;
    
    // Update UI
    const voiceBtn = document.getElementById('voiceBtn');
    const voiceStatus = document.getElementById('voiceStatus');
    
    if (voiceBtn) {
        voiceBtn.classList.remove('listening');
        voiceBtn.innerHTML = '<i class="fas fa-microphone"></i>';
    }
    
    if (voiceStatus) {
        voiceStatus.classList.add('hidden');
    }
}

function updateEmotionAnalysis(data) {
    const emotionAnalysis = document.getElementById('emotionAnalysis');
    if (!emotionAnalysis) return; // Skip if element doesn't exist
    
    const html = `
        <div class="emotion-info">
            <div class="emotion-label">${data.emotion_label.toUpperCase()}</div>
            <div class="emotion-bar-container">
                <div class="emotion-bar ${data.distress_detected ? 'distressed' : 'calm'}" 
                     style="width: ${data.distress_score * 100}%"></div>
            </div>
            <div style="font-size: 0.75rem; color: #6b7280; margin-top: 0.25rem;">
                Confidence: ${(data.distress_score * 100).toFixed(1)}%
            </div>
        </div>
    `;
    emotionAnalysis.innerHTML = html;
}

function updateSessionStats(data) {
    const sessionStats = document.getElementById('sessionStats');
    if (!sessionStats) return; // Skip if element doesn't exist
    
    const avgDistress = distressScores.length > 0
        ? (distressScores.reduce((a, b) => a + b, 0) / distressScores.length).toFixed(2)
        : 0;
    const maxDistress = distressScores.length > 0 
        ? Math.max(...distressScores).toFixed(2)
        : 0;
    
    const messageCountEl = document.getElementById('messageCount');
    const avgDistressEl = document.getElementById('avgDistress');
    const maxDistressEl = document.getElementById('maxDistress');
    
    if (messageCountEl) messageCountEl.textContent = messageCount;
    if (avgDistressEl) avgDistressEl.textContent = avgDistress;
    if (maxDistressEl) maxDistressEl.textContent = maxDistress;
}

function resetChat() {
    if (confirm('Are you sure you want to reset the conversation?')) {
        const chatMessages = document.getElementById('chatMessages');
        if (chatMessages) {
            chatMessages.innerHTML = `
                <div class="welcome-message">
                    <h2>Welcome to PFA Support</h2>
                    <p>I'm here to provide psychological first aid and emotional support.</p>
                    <p>Please share what's on your mind, and I'll do my best to help.</p>
                </div>
            `;
        }
        
        messageCount = 0;
        distressScores = [];
        emotionCounts = { joy: 0, sadness: 0, anger: 0, fear: 0, neutral: 0 };
        sessionStartTime = Date.now();
        
        updateSessionStats({});
        
        const emotionAnalysis = document.getElementById('emotionAnalysis');
        if (emotionAnalysis) {
            emotionAnalysis.innerHTML = '<p class="placeholder">Chat to analyze emotions</p>';
        }
        
        // Notify API
        const token = localStorage.getItem('accessToken');
        if (token) {
            fetch(`${API_BASE_URL}/chat/reset`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`,
                },
                body: JSON.stringify({ user_id: USER_ID }),
            }).catch(console.error);
        }
    }
}

// ==================== Assessment Modal ====================

function setupAssessmentForm() {
    const ranges = [
        { id: 'overallDistress', display: 'distressValue' },
        { id: 'anxietyLevel', display: 'anxietyValue' },
        { id: 'depressionLevel', display: 'depressionValue' },
        { id: 'copingStrength', display: 'copingValue' },
    ];
    
    ranges.forEach(range => {
        const input = document.getElementById(range.id);
        const display = document.getElementById(range.display);
        input.addEventListener('input', () => {
            display.textContent = input.value;
        });
    });
    
    assessmentForm.addEventListener('submit', handleAssessmentSubmit);
}

function openAssessmentModal() {
    assessmentModal.classList.add('active');
}

async function handleAssessmentSubmit(e) {
    e.preventDefault();
    
    const data = {
        overall_distress: parseFloat(document.getElementById('overallDistress').value) / 10,
        anxiety_level: parseFloat(document.getElementById('anxietyLevel').value) / 10,
        depression_level: parseFloat(document.getElementById('depressionLevel').value) / 10,
        coping_strength: parseFloat(document.getElementById('copingStrength').value) / 10,
        notes: document.getElementById('assessmentNotes').value,
    };
    
    try {
        const token = localStorage.getItem('accessToken');
        if (!token) {
            showNotification('Please login to save assessment', 'error');
            return;
        }
        
        const response = await fetch(`${API_BASE_URL}/assessment?user_id=${USER_ID}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
            },
            body: JSON.stringify(data),
        });
        
        if (response.ok) {
            showNotification('Assessment saved successfully!', 'success');
            assessmentModal.classList.remove('active');
            assessmentForm.reset();
        }
    } catch (error) {
        console.error('Error saving assessment:', error);
        showNotification('Failed to save assessment', 'error');
    }
}

// ==================== Resources Modal ====================

function openResourcesModal() {
    resourcesModal.classList.add('active');
    loadResources();
}

async function loadResources() {
    const resourcesList = document.getElementById('resourcesList');
    resourcesList.innerHTML = '<div class="loading">Loading resources...</div>';
    
    try {
        const response = await fetch(`${API_BASE_URL}/resources`);
        const data = await response.json();
        
        if (data.categories.length === 0) {
            resourcesList.innerHTML = '<p>No resources available</p>';
            return;
        }
        
        let html = '';
        
        for (const category of data.categories) {
            const catResponse = await fetch(`${API_BASE_URL}/resources/${category}`);
            const catData = await catResponse.json();
            
            html += `<div class="resource-category">
                <h3>${category}</h3>
            `;
            
            catData.resources.forEach(resource => {
                html += `
                    <div class="resource-entry">
                        <strong>${resource.title}</strong>
                        <p>${resource.description}</p>
                        ${resource.url ? `<a href="${resource.url}" target="_blank">Visit Website</a>` : ''}
                        ${resource.phone ? `<a href="tel:${resource.phone}">${resource.phone}</a>` : ''}
                    </div>
                `;
            });
            
            html += '</div>';
        }
        
        resourcesList.innerHTML = html;
    } catch (error) {
        console.error('Error loading resources:', error);
        resourcesList.innerHTML = '<p>Failed to load resources</p>';
    }
}

// ==================== Utility Functions ====================

function handleLogout() {
    if (confirm('Are you sure you want to logout?')) {
        localStorage.removeItem('accessToken');
        localStorage.removeItem('sessionId');
        localStorage.removeItem('userId');
        window.location.href = 'signin.html';
    }
}

function showLoading(show) {
    if (show) {
        loadingIndicator.classList.add('active');
    } else {
        loadingIndicator.classList.remove('active');
    }
}

function showNotification(message, type = 'info') {
    // Create toast notification
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    toast.style.cssText = `
        position: fixed;
        bottom: 2rem;
        left: 2rem;
        background: ${type === 'error' ? '#ef4444' : type === 'warning' ? '#f59e0b' : '#10b981'};
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 0.375rem;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
        z-index: 999;
        animation: slideIn 0.3s ease-out;
    `;
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ==================== Keyboard Shortcuts ====================

document.addEventListener('keydown', (e) => {
    // Alt+R to reset
    if (e.altKey && e.key === 'r') {
        e.preventDefault();
        resetChat();
    }
    
    // Alt+A for assessment
    if (e.altKey && e.key === 'a') {
        e.preventDefault();
        openAssessmentModal();
    }
});

// ==================== Tab Switching ====================

function switchTab(e) {
    const targetTab = e.currentTarget.dataset.tab;
    
    // Update active tab button
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    e.currentTarget.classList.add('active');
    
    // Update active tab content
    document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
    
    if (targetTab === 'chat') {
        document.getElementById('chatTab').classList.add('active');
    } else if (targetTab === 'dashboard') {
        document.getElementById('dashboardTab').classList.add('active');
        updateDashboard();
    }
}

// ==================== Dashboard Functions ====================

function updateDashboard() {
    // Update session stats
    document.getElementById('totalMessages').textContent = messageCount;
    
    const sessionMinutes = Math.floor((Date.now() - sessionStartTime) / 60000);
    document.getElementById('sessionDuration').textContent = `${sessionMinutes} min`;
    
    // Update emotion breakdown
    const total = Object.values(emotionCounts).reduce((a, b) => a + b, 0);
    if (total > 0) {
        Object.keys(emotionCounts).forEach(emotion => {
            const percent = (emotionCounts[emotion] / total * 100).toFixed(1);
            const emotionItem = document.querySelector(`.emotion-item .emotion-label:contains('${emotion}')`);
            if (emotionItem) {
                const parent = emotionItem.closest('.emotion-item');
                parent.querySelector('.emotion-fill').style.width = `${percent}%`;
                parent.querySelector('.emotion-percent').textContent = `${percent}%`;
            }
        });
    }
    
    // Update distress stats
    if (distressScores.length > 0) {
        const current = distressScores[distressScores.length - 1];
        const avg = (distressScores.reduce((a, b) => a + b, 0) / distressScores.length).toFixed(2);
        const peak = Math.max(...distressScores).toFixed(2);
        
        document.getElementById('currentDistress').textContent = current < 0.3 ? 'Low' : current < 0.7 ? 'Moderate' : 'High';
        document.getElementById('avgDistress').textContent = avg;
        document.getElementById('peakDistress').textContent = peak;
        
        // Draw simple distress chart
        drawDistressChart();
    }
    
    // Session insights
    const insights = document.getElementById('sessionInsights');
    if (messageCount > 0) {
        const dominantEmotion = Object.keys(emotionCounts).reduce((a, b) => 
            emotionCounts[a] > emotionCounts[b] ? a : b
        );
        const avgDistress = distressScores.length > 0 
            ? (distressScores.reduce((a, b) => a + b, 0) / distressScores.length).toFixed(2)
            : 0;
        
        insights.innerHTML = `
            <div class="insight-item">
                <i class="fas fa-lightbulb"></i>
                <p>Dominant emotion: <strong>${dominantEmotion}</strong></p>
            </div>
            <div class="insight-item">
                <i class="fas fa-heart"></i>
                <p>Average distress: <strong>${avgDistress}</strong></p>
            </div>
            <div class="insight-item">
                <i class="fas fa-comments"></i>
                <p>Messages exchanged: <strong>${messageCount}</strong></p>
            </div>
        `;
    }
}

function drawDistressChart() {
    const canvas = document.getElementById('distressCanvas');
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;
    
    // Clear canvas
    ctx.clearRect(0, 0, width, height);
    
    if (distressScores.length === 0) return;
    
    // Draw axes
    ctx.strokeStyle = '#e5e7eb';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(30, 10);
    ctx.lineTo(30, height - 20);
    ctx.lineTo(width - 10, height - 20);
    ctx.stroke();
    
    // Draw line chart
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 2;
    ctx.beginPath();
    
    const stepX = (width - 40) / Math.max(distressScores.length - 1, 1);
    const stepY = height - 30;
    
    distressScores.forEach((score, index) => {
        const x = 30 + index * stepX;
        const y = height - 20 - (score * stepY);
        
        if (index === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
        
        // Draw points
        ctx.fillStyle = '#ef4444';
        ctx.fillRect(x - 2, y - 2, 4, 4);
    });
    
    ctx.stroke();
}

// ==================== Animations ====================

const style = document.createElement('style');
style.textContent = `
    @keyframes slideOut {
        to {
            transform: translateX(-100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);
