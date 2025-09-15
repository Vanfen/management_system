// Get customer data from the HTML
const customerId = document.getElementById('customer-data').dataset.customerId; 
const customerName = document.getElementById('customer-data').dataset.customerName;
let telegramLinked = document.getElementById('customer-data').dataset.telegramLinked === 'true';
let telegramChatId = document.getElementById('customer-data').dataset.telegramChatId;
let lastMessageId = null;
let statusPollingInterval = null;
let lastInvoiceUpdates = new Map(); // Track last known invoice statuses

// WebSocket variables
let websocket = null;
let reconnectAttempts = 0;
let maxReconnectAttempts = 5;
let reconnectInterval = 1000; // Start with 1 second

// Variables for file handling
let selectedFiles = [];

// Variables for infinite scroll
let messagesOffset = 0;
const messagesLimit = 20;
let isLoadingMessages = false;
let allMessagesLoaded = false;

document.addEventListener('DOMContentLoaded', function() {
    // Initialize the UI based on current status
    updateUIForTelegramStatus(telegramLinked, telegramChatId);
    
    // Start status polling to check for connection changes
    startStatusPolling();
    
    // Initialize WebSocket connection if customer is linked
    if (telegramLinked && telegramChatId) {
        // initializeWebSocket();
    }
    
    // Copy token button
    document.getElementById('copy-token-btn').addEventListener('click', function() {
        const tokenInput = document.getElementById('telegram-token');
        tokenInput.select();
        document.execCommand('copy');
        
        // Show toast
        const toast = document.createElement('div');
        toast.className = 'toast align-items-center text-white bg-success';
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    <i class="fas fa-check-circle me-2"></i>
                    Token copied to clipboard!
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        `;
        
        document.querySelector('.toast-container').appendChild(toast);
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        // Remove toast after it's hidden
        toast.addEventListener('hidden.bs.toast', function() {
            toast.remove();
        });
    });
    
    // Send message form
    document.getElementById('send-message-form').addEventListener('submit', function(e) {
        e.preventDefault();
        const messageInput = document.getElementById('message-input');
        const message = messageInput.value.trim();
        
        if (message || selectedFiles.length > 0) {
            sendMessage(message);
            messageInput.value = '';
            clearFileAttachments();
        }
    });
    
    // Setup file attachment
    const attachFileBtn = document.getElementById('attach-file-btn');
    const fileInput = document.getElementById('file-input');
    
    attachFileBtn.addEventListener('click', function() {
        fileInput.click();
    });
    
    fileInput.addEventListener('change', function(event) {
        handleFileSelection(event.target.files);
    });
    
    // Clean up WebSocket and polling when leaving the page
    window.addEventListener('beforeunload', function() {
        if (websocket) {
            websocket.close();
        }
        if (statusPollingInterval) {
            clearInterval(statusPollingInterval);
        }
    });
    
    // Ensure scroll to bottom after page is fully loaded
    window.addEventListener('load', function() {
        // Small delay to ensure all content is rendered
        setTimeout(() => {
            const messagesContainer = document.getElementById('messages-container');
            if (messagesContainer && messagesContainer.scrollHeight > 0) {
                scrollToBottom();
            }
        }, 500);
    });

    // Add scroll listener for infinite scroll
    const messagesContainer = document.getElementById('messages-container');
    messagesContainer.addEventListener('scroll', function() {
        // If scrolled to the top and not currently loading, load more messages
        if (messagesContainer.scrollTop === 0 && !isLoadingMessages && !allMessagesLoaded) {
            loadMoreMessages();
        }
    });
});

// WebSocket Functions
function initializeWebSocket() {
    if (!telegramLinked || !telegramChatId) {
        console.log('Customer not linked to Telegram, skipping WebSocket initialization');
        return;
    }
    
    connectWebSocket();
}

function connectWebSocket() {
    const accessToken = localStorage.getItem('access_token');
    if (!accessToken) {
        console.error('No access token found for WebSocket connection');
        return;
    }
    
    // Determine WebSocket protocol based on current protocol
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/chat/${customerId}?token=${encodeURIComponent(accessToken)}`;
    
    try {
        console.log('Creating WebSocket connection to:', wsUrl);
        websocket = new WebSocket(wsUrl);
        
        websocket.onopen = function(event) {
            console.log('WebSocket onopen triggered - connection established!', event);
            reconnectAttempts = 0;
            reconnectInterval = 1000; // Reset reconnect interval
            
            // Send ping to keep connection alive
            startHeartbeat();
            
            // Show success message
            showToast('WebSocket connected successfully!', 'success');
        };
        
        websocket.onmessage = function(event) {
            console.log('WebSocket message received:', event.data);
            try {
                const message = JSON.parse(event.data);
                console.log('Parsed message:', message);
                handleWebSocketMessage(message);
            } catch (error) {
                console.error('Error parsing WebSocket message:', error, 'Raw data:', event.data);
            }
        };
        
        websocket.onclose = function(event) {
            console.log('WebSocket closed:', {
                code: event.code,
                reason: event.reason,
                wasClean: event.wasClean,
                timestamp: new Date().toISOString()
            });
            websocket = null;
            
            // Show specific error messages based on close codes
            if (event.code === 1006) {
                console.error('WebSocket closed abnormally (1006) - likely network/proxy issue');
                showToast('Connection lost due to network issue. Trying to reconnect...', 'warning');
            } else if (event.code === 4001) {
                console.error('WebSocket authentication failed');
                showToast('Authentication failed. Please refresh and login again.', 'danger');
                return; // Don't attempt to reconnect on auth failure
            } else if (event.code === 4003) {
                console.error('WebSocket access denied');
                showToast('Access denied to this chat.', 'danger');
                return; // Don't attempt to reconnect on access denial
            }
            
            // Try to reconnect if it wasn't a manual close
            if (event.code !== 1000 && reconnectAttempts < maxReconnectAttempts) {
                setTimeout(attemptReconnect, reconnectInterval);
            }
        };
        
        websocket.onerror = function(error) {
            console.error('WebSocket error occurred:', {
                error: error,
                readyState: websocket ? websocket.readyState : 'null',
                url: wsUrl,
                timestamp: new Date().toISOString()
            });
        };
        
    } catch (error) {
        console.error('Error creating WebSocket connection:', error);
        setTimeout(attemptReconnect, reconnectInterval);
    }
}

function attemptReconnect() {
    if (reconnectAttempts >= maxReconnectAttempts) {
        console.log('Max reconnection attempts reached');
        showToast('Connection lost. Please refresh the page.', 'danger');
        return;
    }
    
    reconnectAttempts++;
    reconnectInterval = Math.min(reconnectInterval * 2, 30000); // Exponential backoff, max 30 seconds
    
    console.log(`Attempting to reconnect... (${reconnectAttempts}/${maxReconnectAttempts})`);
    connectWebSocket();
}

function handleWebSocketMessage(message) {
    console.log('Received WebSocket message:', message);
    
    switch (message.type) {
        case 'connection_status':
            if (message.data.status === 'connected') {
                console.log('WebSocket connection confirmed');
                showToast('Connected to real-time chat', 'success');
            }
            break;
            
        case 'new_message':
            // Add the new message to the chat
            appendMessage(message.data);
            scrollToBottom();
            
            // Play notification sound for customer messages
            // if (message.data.from_customer) {
            //     playNotificationSound();
            // }
            break;
            
        case 'invoice_status_update':
            // Update invoice status in existing messages
            updateInvoiceStatusInMessage(message.data);
            
            // Show notification
            const statusText = getStatusDisplayText(message.data.new_status);
            showToast(`Invoice ${message.data.invoice_number || `#${message.data.invoice_id}`} status updated to ${statusText}`, 'info');
            break;
            
        case 'user_typing':
            // Handle typing indicators (future feature)
            handleTypingIndicator(message.data);
            break;
            
        case 'error':
            console.error('WebSocket error message:', message.data.message);
            showToast('Connection error: ' + message.data.message, 'danger');
            break;
            
        case 'pong':
            // Heartbeat response
            console.log('Heartbeat pong received');
            break;
            
        default:
            console.log('Unknown WebSocket message type:', message.type);
    }
}

function startHeartbeat() {
    // Send ping every 30 seconds to keep connection alive
    setInterval(() => {
        if (websocket && websocket.readyState === WebSocket.OPEN) {
            websocket.send(JSON.stringify({
                type: 'ping',
                data: { timestamp: new Date().toISOString() }
            }));
        }
    }, 30000);
}

function handleTypingIndicator(data) {
    // Future feature: show typing indicators
    console.log('Typing indicator:', data);
}

function updateInvoiceStatusInMessage(updateData) {
    // Find the message element and update the invoice status
    const messageElement = document.querySelector(`[data-message-id="${updateData.message_id}"]`);
    if (messageElement) {
        const invoiceInfoElement = messageElement.querySelector('.invoice-info');
        if (invoiceInfoElement) {
            const statusText = getStatusDisplayText(updateData.new_status);
            const statusClass = getStatusClass(updateData.new_status);
            
            // Update the status badge
            const statusBadge = invoiceInfoElement.querySelector('.invoice-status-badge');
            if (statusBadge) {
                statusBadge.textContent = statusText;
                statusBadge.className = `invoice-status-badge ${statusClass}`;
            }
        }
        
        // Update our tracking
        if (updateData.invoice_id) {
            lastInvoiceUpdates.set(updateData.invoice_id, updateData.new_status);
        }
    }
}

// Deprecated polling functions - replaced by WebSocket
function startMessagePolling() {
    console.warn('Message polling is deprecated, using WebSocket instead');
    // No longer starts polling - WebSocket handles real-time updates
}

// Legacy polling function - replaced by WebSocket
function checkForNewMessages() {
    console.warn('checkForNewMessages is deprecated - using WebSocket instead');
}

// Load messages
function loadMessages() {
    // Reset state for infinite scroll
    messagesOffset = 0;
    allMessagesLoaded = false;
    const messagesContainer = document.getElementById('messages-list');
    messagesContainer.innerHTML = ''; // Clear existing messages
    
    // Initial load
    loadMoreMessages(true);
}

// Load more messages for infinite scroll
function loadMoreMessages(isInitialLoad = false) {
    if (isLoadingMessages || allMessagesLoaded) {
        return;
    }

    isLoadingMessages = true;
    const loadingSpinner = document.getElementById('loading-messages');
    const noMessagesElement = document.getElementById('no-messages');
    const messagesContainer = document.getElementById('messages-container');
    const messagesList = document.getElementById('messages-list');
    const topMessage = messagesList.firstChild; // Get the current top message before adding new ones
    
    // Show main spinner on initial load, or a smaller one for subsequent loads
    if (isInitialLoad) {
        loadingSpinner.style.display = 'block';
        noMessagesElement.style.display = 'none';
    } else {
        // You could add a smaller spinner at the top of the message list here
    }

    const accessToken = localStorage.getItem('access_token');
    
    fetch(`/api/telegram/customer/messages/${customerId}?limit=${messagesLimit}&offset=${messagesOffset}`, {
        headers: {
            'Authorization': `Bearer ${accessToken}`
        }
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Failed to load messages');
        }
        return response.json();
    })
    .then(data => {
        if (data.messages && data.messages.length > 0) {
            // Prepend messages. The API returns them newest-first, so no need to reverse.
            data.messages.forEach(message => {
                prependMessage(message);
            });

            messagesOffset += data.messages.length;

            if (isInitialLoad) {
                // For the first load, scroll to the bottom
                scrollToBottom();
            } else if (topMessage) {
                // For subsequent loads, maintain the scroll position by keeping the old top message in view
                topMessage.scrollIntoView({ behavior: 'auto', block: 'start' });
            }
        } else {
            // No more messages to load
            allMessagesLoaded = true;
            if (isInitialLoad) {
                noMessagesElement.style.display = 'block';
            }
        }
    })
    .catch(error => {
        console.error('Error loading messages:', error);
        if (isInitialLoad) {
            messagesList.innerHTML = `
                <div class="alert alert-danger">
                    Failed to load messages. Please try again later.
                </div>
            `;
        }
    })
    .finally(() => {
        isLoadingMessages = false;
        if (isInitialLoad) {
            loadingSpinner.style.display = 'none';
        }
    });
}

// Send message
function sendMessage(message) {
    const messageInput = document.getElementById('message-input');
    const sendButton = document.getElementById('send-message-btn');
    
    // Disable input and button
    messageInput.disabled = true;
    sendButton.disabled = true;
    sendButton.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Sending...';
    
    // Get access token
    const accessToken = localStorage.getItem('access_token');
    
    // Create form data for multipart/form-data
    const formData = new FormData();
    formData.append('telegram_id', telegramChatId || '');
    formData.append('message', message);
    
    // Add selected files to form data
    if (selectedFiles.length > 0) {
        for (let i = 0; i < selectedFiles.length; i++) {
            formData.append('attachments', selectedFiles[i]);
        }
    }
    
    // Send request to API - use the accountant/send-message endpoint
    fetch('/api/telegram/accountant/send-message', {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${accessToken}`
            // Don't set Content-Type; browser will set it with boundary for FormData
        },
        body: formData
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Failed to send message');
        }
        return response.json();
    })
    .then(data => {
        console.log("Message sent successfully, response:", data);
        
        // Add message to UI
        const tempMessage = {
            id: data.message_id,
            content: message,
            from_customer: false,
            from_accountant_name: 'You',
            timestamp: data.timestamp,
            delivered: false,
            attachments: data.attachments || null
        };
        
        // Clear selected files
        clearFileAttachments();
        
        // Update lastMessageId
        lastMessageId = data.message_id;
        
        // appendMessage(tempMessage); // This will be handled by WebSocket broadcast
        // scrollToBottom();
        
        // Re-enable input and button
        messageInput.disabled = false;
        sendButton.disabled = false;
        sendButton.innerHTML = '<i class="fas fa-paper-plane me-1"></i> Send';
        messageInput.focus();
    })
    .catch(error => {
        console.error('Error sending message:', error);
        
        // Show error
        const messagesContainer = document.getElementById('messages-container');
        const errorAlert = document.createElement('div');
        errorAlert.className = 'alert alert-danger mb-2';
        errorAlert.innerHTML = 'Failed to send message. Please try again.';
        messagesContainer.appendChild(errorAlert);
        
        // Remove error after 3 seconds
        setTimeout(() => {
            errorAlert.remove();
        }, 3000);
        
        // Re-enable input and button
        messageInput.disabled = false;
        sendButton.disabled = false;
        sendButton.innerHTML = '<i class="fas fa-paper-plane me-1"></i> Send';
    });
}

// Append message to UI
function appendMessage(message) {
    const messagesContainer = document.getElementById('messages-list');
    const messageElement = createMessageElement(message);
    messagesContainer.appendChild(messageElement);
    
    // Track invoice status if this is an invoice message
    if (message.is_invoice && message.invoice_id) {
        lastInvoiceUpdates.set(message.invoice_id, message.invoice_status);
    }
    
    // Hide no messages element if visible
    document.getElementById('no-messages').style.display = 'none';
}

// Prepend messages to UI for infinite scroll
function prependMessage(message) {
    const messagesContainer = document.getElementById('messages-list');
    const messageElement = createMessageElement(message);
    messagesContainer.insertBefore(messageElement, messagesContainer.firstChild);
    
    // Track invoice status if this is an invoice message
    if (message.is_invoice && message.invoice_id) {
        lastInvoiceUpdates.set(message.invoice_id, message.invoice_status);
    }
}

// Create a message element from message data
function createMessageElement(message) {
    const messageElement = document.createElement('div');
    
    // Format timestamp
    let formattedTime = '';
    let formattedDate = '';
    try {
        const timestamp = new Date(message.timestamp);
        formattedTime = timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        formattedDate = timestamp.toLocaleDateString();
    } catch (error) {
        console.error("Error formatting timestamp:", error, message);
        formattedTime = 'Unknown';
        formattedDate = 'Unknown date';
    }
    
    // Check if from customer or accountant
    const isFromCustomer = message.from_customer;
    
    // Check if has attachments
    const hasAttachments = message.attachments && message.attachments.length > 0;
    
    messageElement.className = `message-bubble ${isFromCustomer ? 'message-customer' : 'message-accountant'}`;
    messageElement.dataset.messageId = message.id;
    
    // Create message content with new professional styling
    let messageContent = `
        <div class="message-content">
            ${message.content}
            <div class="message-timestamp">${formattedTime}</div>
    `;
    
    // Add attachment links if there are attachments
    if (hasAttachments) {
        messageContent += `<div class="message-attachments">`;
        
        // Add attachments with preview for images
        message.attachments.forEach((attachment, index) => {
            // Determine file type based on extension
            const fileName = attachment.split('/').pop();
            const fileExt = fileName.split('.').pop().toLowerCase();
            const isImage = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg', 'webp'].includes(fileExt);
            
            // Generate appropriate file icon
            let fileIcon = 'fa-file';
            if (isImage) {
                fileIcon = 'fa-file-image';
            } else if (['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm'].includes(fileExt)) {
                fileIcon = 'fa-file-video';
            } else if (['mp3', 'wav', 'ogg', 'flac', 'm4a'].includes(fileExt)) {
                fileIcon = 'fa-file-audio';
            } else if (fileExt === 'pdf') {
                fileIcon = 'fa-file-pdf';
            } else if (['doc', 'docx'].includes(fileExt)) {
                fileIcon = 'fa-file-word';
            } else if (['xls', 'xlsx'].includes(fileExt)) {
                fileIcon = 'fa-file-excel';
            }
            
            if (isImage) {
                // For images, create a container that will be populated after fetching the image
                const imageContainerId = `image-container-${message.id}-${index}`;
                messageContent += `
                    <div id="${imageContainerId}" class="image-loading">
                        <div class="spinner-border spinner-border-sm" role="status">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                    </div>
                    <a href="javascript:void(0);" class="attachment-link" 
                       onclick="downloadAttachment('${attachment}', '${fileName}')">
                        <i class="fas fa-download me-1"></i> ${fileName}
                    </a>
                `;
                
                // Fetch the image after the message is added to the DOM
                setTimeout(() => {
                    fetchImage(attachment, imageContainerId);
                }, 0);
            } else {
                // For non-images, show the file icon and name
                messageContent += `
                    <a href="javascript:void(0);" class="attachment-link" 
                       onclick="downloadAttachment('${attachment}', '${fileName}')">
                        <i class="fas ${fileIcon} me-1"></i> ${fileName}
                    </a>
                `;
            }
        });
        
        messageContent += `</div>`;
    }
    
    // Add invoice status and information if this is an invoice message
    if (message.is_invoice && message.invoice_id) {
        // Determine status display text and class
        let statusText = 'Pending';
        let statusClass = 'pending';
        
        if (message.invoice_status) {
            switch(message.invoice_status.toLowerCase()) {
                case 'paid':
                    statusText = 'Paid';
                    statusClass = 'paid';
                    break;
                case 'cancelled':
                    statusText = 'Declined';
                    statusClass = 'cancelled';
                    break;
                case 'sent':
                    statusText = 'Pending';
                    statusClass = 'pending';
                    break;
                case 'draft':
                    statusText = 'Draft';
                    statusClass = 'draft';
                    break;
                default:
                    statusText = message.invoice_status;
                    statusClass = 'pending';
            }
        }
        
        messageContent += `
            <div class="invoice-info">
                <div class="invoice-info-item">
                    <span class="invoice-info-label">Invoice:</span>
                    <span class="invoice-info-value">${message.invoice_number || `#${message.invoice_id}`}</span>
                </div>
                ${message.invoice_amount ? `
                    <div class="invoice-info-item">
                        <span class="invoice-info-label">Amount:</span>
                        <span class="invoice-info-value">$${message.invoice_amount.toFixed(2)}</span>
                    </div>
                ` : ''}
                <div class="invoice-info-item">
                    <span class="invoice-info-label">Status:</span>
                    <span class="invoice-status-badge ${statusClass}">${statusText}</span>
                </div>
            </div>
        `;
    }
    
    messageContent += `</div>`;
    
    messageElement.innerHTML = messageContent;
    return messageElement;
}


// Function to fetch and display image
function fetchImage(filePath, containerId) {
    const accessToken = localStorage.getItem('access_token');
    console.log("Fetching image:", filePath);
    fetch('/api/files/get_file', {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${accessToken}`,
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ file_path: filePath })
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Failed to fetch image');
        }
        return response.blob();
    })
    .then(blob => {
        const imageUrl = URL.createObjectURL(blob);
        const container = document.getElementById(containerId);
        container.innerHTML = `
        <div id="lightbox" style="
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.8);
            z-index: 9999;
            justify-content: center;
            align-items: center;
        ">
            <img id="lightbox-img" src="" style="max-width: 90%; max-height: 90%; border-radius: 8px;">
        </div>
            <img src="${imageUrl}" alt="Attachment" class="img-fluid rounded" style="max-height: 200px; cursor: pointer;" 
                 onclick="viewImage('${imageUrl}')">
        `;
    })
    .catch(error => {
        console.error('Error fetching image:', error);
        const container = document.getElementById(containerId);
        container.innerHTML = `
            <div class="text-danger">
                <i class="fas fa-exclamation-circle me-1"></i>
                Failed to load image
            </div>
        `;
    });
}

// Handle file selection
function handleFileSelection(files) {
    if (!files || files.length === 0) return;
    
    // Store selected files
    selectedFiles = Array.from(files);
    
    // Show preview
    showFilePreview();
}

// Show file preview
function showFilePreview() {
    const filePreview = document.getElementById('file-preview');
    filePreview.innerHTML = '';
    filePreview.style.display = 'block';
    
    // Create file preview elements
    selectedFiles.forEach((file, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-preview-item';
        
        // Determine file icon
        let fileIcon = 'fa-file';
        if (file.type.startsWith('image/')) fileIcon = 'fa-file-image';
        else if (file.type.startsWith('video/')) fileIcon = 'fa-file-video';
        else if (file.type.startsWith('audio/')) fileIcon = 'fa-file-audio';
        else if (file.type.includes('pdf')) fileIcon = 'fa-file-pdf';
        else if (file.type.includes('word') || file.name.endsWith('.doc') || file.name.endsWith('.docx')) fileIcon = 'fa-file-word';
        else if (file.type.includes('excel') || file.name.endsWith('.xls') || file.name.endsWith('.xlsx')) fileIcon = 'fa-file-excel';
        
        fileItem.innerHTML = `
            <i class="fas ${fileIcon} text-primary me-2"></i>
            <span class="flex-grow-1">${file.name} (${formatFileSize(file.size)})</span>
            <button type="button" class="btn btn-sm btn-outline-danger ms-2" data-index="${index}">
                <i class="fas fa-times"></i>
            </button>
        `;
        
        filePreview.appendChild(fileItem);
    });
    
    // Add event listeners to remove buttons
    const removeButtons = filePreview.querySelectorAll('button[data-index]');
    removeButtons.forEach(button => {
        button.addEventListener('click', function() {
            const index = parseInt(button.dataset.index);
            selectedFiles.splice(index, 1);
            
            if (selectedFiles.length === 0) {
                filePreview.style.display = 'none';
            } else {
                showFilePreview(); // Refresh the preview
            }
        });
    });
}

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Clear file attachments
function clearFileAttachments() {
    selectedFiles = [];
    document.getElementById('file-input').value = '';
    document.getElementById('file-preview').style.display = 'none';
}

// Scroll to bottom of messages container
function scrollToBottom() {
    const messagesContainer = document.getElementById('messages-container');
    
    // Use setTimeout to ensure content is fully rendered
    setTimeout(() => {
        // Scroll to the very bottom
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
        
        // Double-check scroll position after a brief delay
        setTimeout(() => {
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }, 100);
    }, 50);
}

// Enhanced scroll to bottom function for mobile compatibility
function scrollToBottom() {
    const messagesContainer = document.getElementById('messages-container');
    
    // Function to perform the actual scroll
    const performScroll = () => {
        // Get the current scroll height
        const scrollHeight = messagesContainer.scrollHeight;
        const clientHeight = messagesContainer.clientHeight;
        
        // Scroll to the very bottom
        messagesContainer.scrollTop = scrollHeight;
        
        // Verify we're at the bottom
        setTimeout(() => {
            if (messagesContainer.scrollTop + clientHeight < scrollHeight) {
                // If not at bottom, try again
                messagesContainer.scrollTop = messagesContainer.scrollHeight;
            }
        }, 50);
    };
    
    // Initial scroll
    performScroll();
    
    // Additional scroll after content is fully loaded
    setTimeout(performScroll, 100);
    setTimeout(performScroll, 300);
}

// Download attachment with authentication
function downloadAttachment(filePath, fileName) {
    // Get access token
    const accessToken = localStorage.getItem('access_token');
    
    console.log("Downloading file:", filePath, fileName);
    
    // Use fetch with blob response to download the file
    fetch('/api/files/download', {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${accessToken}`
        },
        body: new FormData(createDownloadForm(filePath, accessToken))
    })
    .then(response => {
        if (!response.ok) {
            console.error("Download failed with status:", response.status);
            return response.text().then(text => {
                throw new Error(`Failed to download file: ${text}`);
            });
        }
        return response.blob();
    })
    .then(blob => {
        // Create a download link for the blob
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = fileName;
        a.style.display = 'none';
        document.body.appendChild(a);
        a.click();
        
        // Clean up
        URL.revokeObjectURL(url);
        document.body.removeChild(a);
    })
    .catch(error => {
        console.error('Error downloading file:', error);
        alert('Failed to download file: ' + error.message);
    });
}

// Helper function to create a form for downloading files
function createDownloadForm(filePath, token) {
    const form = document.createElement('form');
    
    // Add file path input
    const filePathInput = document.createElement('input');
    filePathInput.type = 'hidden';
    filePathInput.name = 'file_path';
    filePathInput.value = filePath;
    form.appendChild(filePathInput);
    
    // Add token input
    const tokenInput = document.createElement('input');
    tokenInput.type = 'hidden';
    tokenInput.name = 'token';
    tokenInput.value = token;
    form.appendChild(tokenInput);
    
    return form;
}

// Function to view full-size image
function viewImage(imageUrl) {
    const lightbox = document.getElementById('lightbox');
    const lightboxImg = document.getElementById('lightbox-img');
    lightboxImg.src = imageUrl;
    lightbox.style.display = 'flex';
    
    // Close lightbox on click outside the image
    document.getElementById('lightbox').addEventListener('click', function (e) {
        console.log("Lightbox clicked");
        if (e.target.id === 'lightbox' || e.target.id === 'lightbox-img') {
            this.style.display = 'none';
        }
    });
}

// Function to update UI based on Telegram connection status
function updateUIForTelegramStatus(isLinked, chatId) {
    if (isLinked && chatId) {
        // Customer is connected - show chat interface
        document.getElementById('telegram-status').style.display = 'inline-block';
        document.getElementById('telegram-disconnected').style.display = 'none';
        document.getElementById('telegram-setup').style.display = 'none';
        document.getElementById('chat-container').style.display = 'flex';
        
        // Load messages and start WebSocket connection
        loadMessages();
        if (!websocket || websocket.readyState !== WebSocket.OPEN) {
            initializeWebSocket();
        }
        
        // Ensure scroll to bottom after chat container is shown
        setTimeout(() => {
            scrollToBottom();
        }, 100);
        
        // Reduce status polling frequency when connected (check every 10 seconds)
        if (statusPollingInterval) {
            clearInterval(statusPollingInterval);
            statusPollingInterval = setInterval(checkTelegramStatus, 10000);
        }
        
        // Show success toast
        showToast('Customer connected to Telegram!', 'success');
    } else {
        // Customer is not connected - show setup interface
        document.getElementById('telegram-status').style.display = 'none';
        document.getElementById('telegram-disconnected').style.display = 'inline-block';
        document.getElementById('telegram-setup').style.display = 'flex';
        document.getElementById('chat-container').style.display = 'none';
        
        // Close WebSocket connection when not connected
        if (websocket) {
            websocket.close(1000, 'Customer disconnected');
            websocket = null;
        }
        
        // Increase status polling frequency when not connected (check every 90 seconds)
        //if (statusPollingInterval) {
            clearInterval(statusPollingInterval);
            statusPollingInterval = setInterval(checkTelegramStatus, 90000);
        //}
    }
}

// Start polling for status changes
function startStatusPolling() {
    // Poll every 90 seconds for status changes when not connected
    // This will be adjusted when customer connects
    statusPollingInterval = setInterval(checkTelegramStatus, 90000);
}

// Check Telegram connection status
function checkTelegramStatus() {
    const accessToken = localStorage.getItem('access_token');
    
    fetch(`/api/telegram/customer/${customerId}/status`, {
        headers: {
            'Authorization': `Bearer ${accessToken}`
        }
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Failed to check status');
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            const newIsLinked = data.telegram_linked;
            const newChatId = data.telegram_chat_id;
            
            // Check if status has changed
            if (newIsLinked !== telegramLinked || newChatId !== telegramChatId) {
                // Update global variables
                telegramLinked = newIsLinked;
                telegramChatId = newChatId;
                
                // Update UI
                updateUIForTelegramStatus(newIsLinked, newChatId);
            }
        }
    })
    .catch(error => {
        console.error('Error checking Telegram status:', error);
    });
}

// Legacy invoice status polling functions - replaced by WebSocket
// Kept for reference but no longer used

// Function to get display text for status
function getStatusDisplayText(status) {
    if (!status) return 'Pending';
    
    switch(status.toLowerCase()) {
        case 'paid':
            return 'Paid';
        case 'cancelled':
            return 'Declined';
        case 'sent':
            return 'Pending';
        case 'draft':
            return 'Draft';
        default:
            return status;
    }
}

// Function to get CSS class for status
function getStatusClass(status) {
    if (!status) return 'pending';
    
    switch(status.toLowerCase()) {
        case 'paid':
            return 'paid';
        case 'cancelled':
            return 'cancelled';
        case 'sent':
            return 'pending';
        case 'draft':
            return 'draft';
        default:
            return 'pending';
    }
}

// Function to show toast notifications
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type}`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    
    let icon = 'fa-info-circle';
    if (type === 'success') icon = 'fa-check-circle';
    else if (type === 'warning') icon = 'fa-exclamation-triangle';
    else if (type === 'danger') icon = 'fa-times-circle';
    
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                <i class="fas ${icon} me-2"></i>
                ${message}
            </div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    
    document.querySelector('.toast-container').appendChild(toast);
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
    
    // Remove toast after it's hidden
    toast.addEventListener('hidden.bs.toast', function() {
        toast.remove();
    });
}
