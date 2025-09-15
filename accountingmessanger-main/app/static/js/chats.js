// DOM Elements
const chatsContainer = document.getElementById('chats-container');
const loadingIndicator = document.getElementById('loading-indicator');
const noChatsMessage = document.getElementById('no-chats');
const chatSearch = document.getElementById('chat-search');

// Current user information (from profile)
let currentUser = null;

// Initialize the chats page
document.addEventListener('DOMContentLoaded', function() {
    // Set up event listeners
    if (chatSearch) {
        chatSearch.addEventListener('input', filterChats);
    }
    
    // Get user profile from localStorage directly
    initializeWithUserData();
});

// Get user data from localStorage directly instead of waiting for script.js
function initializeWithUserData() {
    try {
        const userData = localStorage.getItem('user_data');
        if (userData) {
            currentUser = JSON.parse(userData);
            // Load all chats
            loadChats();
        } else {
            // If no user data, show error
            showError('User profile not found. Please log in again.');
        }
    } catch (error) {
        console.error('Error getting user data:', error);
        showError('Failed to load user profile. Please refresh the page.');
    }
}

// Function to load all chats
async function loadChats() {
    try {
        console.log("Loading chats...");
        // Show loading indicator
        if (loadingIndicator) loadingIndicator.classList.remove('d-none');
        if (noChatsMessage) noChatsMessage.classList.add('d-none');
        
        // Get access token
        const accessToken = localStorage.getItem('access_token');
        if (!accessToken) {
            console.error('No access token found');
            showError('Authentication failed. Please log in again.');
            return;
        }
        
        // Fetch conversations from API
        console.log("Fetching conversations from API...");
        const response = await fetch('/api/telegram/conversations', {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            }
        });
        
        console.log("API response status:", response.status);
        
        if (response.ok) {
            const conversations = await response.json();
            console.log("Received conversations:", conversations);
            displayChats(conversations);
        } else {
            const errorText = await response.text();
            console.error('Failed to load chats:', response.status, errorText);
            
            if (response.status === 404) {
                // If endpoint not found, it might be that there are no messages yet
                if (noChatsMessage) noChatsMessage.classList.remove('d-none');
            } else {
                showError(`Failed to load chats (${response.status}). Please try again later.`);
            }
        }
    } catch (error) {
        console.error('Error loading chats:', error);
        showError('Failed to load chats: ' + error.message);
    } finally {
        // Hide loading indicator
        if (loadingIndicator) loadingIndicator.classList.add('d-none');
    }
}

// Display chats in the UI
function displayChats(conversations) {
    console.log("Displaying chats, count:", conversations ? conversations.length : 0);
    
    // Hide loading indicator
    if (loadingIndicator) loadingIndicator.classList.add('d-none');
    
    // Clear the container (except the loading and no-chats elements)
    const elementsToKeep = [loadingIndicator, noChatsMessage];
    Array.from(chatsContainer.children).forEach(child => {
        if (!elementsToKeep.includes(child)) {
            child.remove();
        }
    });
    
    // Check if we have any conversations
    if (!conversations || conversations.length === 0) {
        console.log("No conversations found");
        // Show no chats message
        if (noChatsMessage) noChatsMessage.classList.remove('d-none');
        return;
    }
    
    // Create chat cards
    conversations.forEach(chat => {
        try {
            const chatCard = createChatCard(chat);
            chatsContainer.appendChild(chatCard);
        } catch (error) {
            console.error("Error creating chat card:", error, chat);
        }
    });
}

// Create a card element for a chat
function createChatCard(chat) {
    const col = document.createElement('div');
    col.className = 'col-md-6 col-lg-4 mb-4';
    col.dataset.chatId = chat.customer_id;
    
    // Format timestamp
    const timestamp = new Date(chat.last_message.timestamp);
    const formattedTime = timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const formattedDate = timestamp.toLocaleDateString();
    
    // Build the card HTML
    col.innerHTML = `
        <div class="card h-100 ${chat.unread_count > 0 ? 'border-primary' : ''}">
            <div class="card-body">
                <div class="d-flex justify-content-between mb-3">
                    <h5 class="card-title mb-0 text-truncate">
                        ${chat.customer_name}
                        ${chat.unread_count > 0 ? `<span class="badge rounded-pill bg-primary ms-2">${chat.unread_count}</span>` : ''}
                    </h5>
                    ${chat.telegram_linked ? 
                        '<span class="badge bg-success"><i class="fas fa-check me-1"></i>Connected</span>' : 
                        '<span class="badge bg-secondary"><i class="fas fa-times me-1"></i>Not Connected</span>'
                    }
                </div>
                
                <div class="card-text">
                    ${chat.company_name ? `<p class="mb-1 text-muted small">${chat.company_name}</p>` : ''}
                    <div class="chat-preview p-2 rounded bg-light mt-2">
                        <div class="d-flex">
                            <div class="me-2">
                                <i class="fas ${chat.last_message.from_customer ? 'fa-user text-primary' : 'fa-headset text-success'}"></i>
                            </div>
                            <div class="flex-grow-1 overflow-hidden">
                                <p class="mb-1 text-truncate chat-message-preview">
                                    ${chat.last_message.content}
                                </p>
                                <div class="d-flex justify-content-between align-items-center">
                                    <small class="text-muted">${formattedTime}</small>
                                    ${!chat.last_message.from_customer ? 
                                        `<small class="message-status ${chat.last_message.delivered ? 'text-success' : 'text-muted'}">
                                            <i class="fas ${chat.last_message.delivered ? 'fa-check-double' : 'fa-check'}"></i>
                                        </small>` : ''
                                    }
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="mt-3">
                    <a href="/customers/${chat.customer_id}/chat" class="btn btn-sm btn-outline-primary w-100">
                        Open Chat
                    </a>
                </div>
            </div>
            <div class="card-footer bg-white text-muted small text-end">
                ${formattedDate}
            </div>
        </div>
    `;
    
    return col;
}

// Filter chats by search term
function filterChats() {
    const searchTerm = chatSearch.value.toLowerCase();
    const chatCards = chatsContainer.querySelectorAll('.col-md-6');
    
    chatCards.forEach(card => {
        const cardText = card.textContent.toLowerCase();
        if (cardText.includes(searchTerm)) {
            card.style.display = 'block';
        } else {
            card.style.display = 'none';
        }
    });
}

// Show error message
function showError(message) {
    // Hide loading indicator
    if (loadingIndicator) loadingIndicator.classList.add('d-none');
    
    // Create error alert
    const errorAlert = document.createElement('div');
    errorAlert.className = 'col-12';
    errorAlert.innerHTML = `
        <div class="alert alert-danger" role="alert">
            <i class="fas fa-exclamation-circle me-2"></i>
            ${message}
            <button type="button" class="btn btn-sm btn-outline-danger ms-3" onclick="loadChats()">
                <i class="fas fa-sync-alt me-1"></i> Retry
            </button>
        </div>
    `;
    
    // Add to container
    chatsContainer.appendChild(errorAlert);
} 