/**
 * Dashboard JavaScript functionality
 * Handles all dashboard data loading and display
 */

class Dashboard {
    constructor() {
        this.currentUser = null;
        this.refreshIntervals = {};
        this.init();
    }

    async init() {
        try {
            // Load current user info
            await this.loadCurrentUser();
            
            // Load all dashboard data
            await this.loadDashboardStats();
            await this.loadRecentMessages();
            await this.loadRecentActivity();
            
            // Setup auto-refresh for real-time updates
            this.setupAutoRefresh();
            
            // Setup event listeners
            this.setupEventListeners();
            
        } catch (error) {
            console.error('Error initializing dashboard:', error);
            this.showError('Failed to load dashboard data');
        }
    }

    /**
     * Load current user information
     */
    async loadCurrentUser() {
        try {
            const response = await fetch('/api/users/me', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                }
            });

            if (response.ok) {
                this.currentUser = await response.json();
                this.updateWelcomeMessage();
                this.setupRoleBasedVisibility();
            } else {
                throw new Error('Failed to load user information');
            }
        } catch (error) {
            console.error('Error loading current user:', error);
        }
    }

    /**
     * Update welcome message with user name
     */
    updateWelcomeMessage() {
        const welcomeNameElement = document.getElementById('welcome-name');
        if (welcomeNameElement && this.currentUser) {
            // Construct full name from first_name and last_name, or fall back to username
            let displayName = '';
            if (this.currentUser.first_name && this.currentUser.last_name) {
                displayName = `${this.currentUser.first_name} ${this.currentUser.last_name}`;
            } else if (this.currentUser.first_name) {
                displayName = this.currentUser.first_name;
            } else if (this.currentUser.last_name) {
                displayName = this.currentUser.last_name;
            } else {
                displayName = this.currentUser.username;
            }
            
            welcomeNameElement.textContent = displayName;
        }
    }

    /**
     * Setup role-based visibility for dashboard cards
     */
    setupRoleBasedVisibility() {
        if (!this.currentUser) return;

        // Show/hide cards based on user role
        const customersCard = document.getElementById('customers-card');
        const invoicesCard = document.getElementById('invoices-card');

        // Check if user has admin or accountant role
        const hasAdminRole = this.currentUser.roles?.some(role => role.name === 'admin');
        const hasAccountantRole = this.currentUser.roles?.some(role => role.name === 'accountant');

        if (hasAdminRole || hasAccountantRole) {
            if (customersCard) customersCard.style.display = 'block';
            if (invoicesCard) invoicesCard.style.display = 'block';
        }
    }

    /**
     * Load dashboard statistics
     */
    async loadDashboardStats() {
        try {
            // Load stats in parallel
            const statsPromises = [
                this.loadCustomersCount(),
                this.loadUnreadMessagesCount(),
                this.loadPendingInvoicesCount(),
                this.loadActiveChatsCount()
            ];

            await Promise.allSettled(statsPromises);
        } catch (error) {
            console.error('Error loading dashboard stats:', error);
        }
    }

    /**
     * Load total customers count
     */
    async loadCustomersCount() {
        try {
            const response = await fetch('/api/customers?limit=1000', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                }
            });

            if (response.ok) {
                const customers = await response.json();
                const countElement = document.getElementById('total-customers');
                if (countElement) {
                    countElement.textContent = customers.length;
                    this.animateNumber(countElement, customers.length);
                }
            }
        } catch (error) {
            console.error('Error loading customers count:', error);
        }
    }

    /**
     * Load unread messages count
     */
    async loadUnreadMessagesCount() {
        try {
            const response = await fetch('/api/telegram/conversations', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                }
            });

            if (response.ok) {
                const conversations = await response.json();
                let unreadCount = 0;
                
                // Count unread messages across all conversations
                conversations.forEach(conv => {
                    if (conv.unread_count) {
                        unreadCount += conv.unread_count;
                    }
                });

                const countElement = document.getElementById('unread-messages');
                if (countElement) {
                    countElement.textContent = unreadCount;
                    this.animateNumber(countElement, unreadCount);
                    
                    // Update badge color based on unread count
                    const card = countElement.closest('.stat-card');
                    if (card) {
                        card.classList.toggle('urgent', unreadCount > 10);
                    }
                }
            }
        } catch (error) {
            console.error('Error loading unread messages count:', error);
        }
    }

    /**
     * Load pending invoices count
     */
    async loadPendingInvoicesCount() {
        try {
            const response = await fetch('/api/invoices/all_invoices', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
                    'Content-Type': 'application/json'
                }
            });

            if (response.ok) {
                const invoices = await response.json();
                const pendingInvoices = invoices.filter(invoice => 
                    invoice.status === 'draft' || invoice.status === 'sent'
                );

                const countElement = document.getElementById('pending-invoices');
                if (countElement) {
                    countElement.textContent = pendingInvoices.length;
                    this.animateNumber(countElement, pendingInvoices.length);
                }
            }
        } catch (error) {
            console.error('Error loading pending invoices count:', error);
        }
    }

    /**
     * Load active chats count
     */
    async loadActiveChatsCount() {
        try {
            const response = await fetch('/api/telegram/conversations', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                }
            });

            if (response.ok) {
                const conversations = await response.json();
                // Count all conversations as active chats (since they have messages)
                const activeChats = conversations.filter(conv => 
                    conv.last_message && conv.last_message.timestamp
                );

                const countElement = document.getElementById('active-chats');
                if (countElement) {
                    countElement.textContent = activeChats.length;
                    this.animateNumber(countElement, activeChats.length);
                }
            }
        } catch (error) {
            console.error('Error loading active chats count:', error);
        }
    }

    /**
     * Load recent messages
     */
    async loadRecentMessages() {
        try {
            const response = await fetch('/api/telegram/conversations', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                }
            });

            if (response.ok) {
                const conversations = await response.json();
                this.displayRecentMessages(conversations.slice(0, 5)); // Show latest 5
            }
        } catch (error) {
            console.error('Error loading recent messages:', error);
            this.displayRecentMessagesError();
        }
    }

    /**
     * Display recent messages in the dashboard
     */
    displayRecentMessages(conversations) {
        const container = document.getElementById('recent-messages-list');
        if (!container) return;

        if (conversations.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4 text-muted">
                    <i class="fas fa-inbox fa-2x mb-2"></i>
                    <p>No recent messages</p>
                </div>
            `;
            return;
        }

        const messagesHTML = conversations.map(conv => {
            console.log(conv);
            const timeAgo = this.formatTimeAgo(new Date(conv.last_message.timestamp));
            const isUnread = conv.unread_count > 0;
            
            return `
                <div class="message-item d-flex align-items-center p-3 border-bottom ${isUnread ? 'unread' : ''}" 
                     onclick="window.location.href='/customers/${conv.customer_id}/chat'">
                    <div class="avatar me-3">
                        <div class="bg-primary text-white rounded-circle d-flex align-items-center justify-content-center" 
                             style="width: 40px; height: 40px;">
                            ${conv.customer_name.charAt(0).toUpperCase()}
                        </div>
                    </div>
                    <div class="flex-grow-1 overflow-hidden">
                        <div class="d-flex justify-content-between align-items-start">
                            <h6 class="mb-1 fw-bold text-truncate">${conv.customer_name}</h6>
                            <small class="text-muted flex-shrink-0 ms-2">${timeAgo}</small>
                        </div>
                        <p class="mb-1 text-truncate dashboard-message-preview">${conv.last_message.content}</p>
                        ${isUnread ? `<span class="badge bg-primary">${conv.unread_count} unread</span>` : ''}
                    </div>
                </div>
            `;
        }).join('');

        container.innerHTML = messagesHTML;
    }

    /**
     * Display error state for recent messages
     */
    displayRecentMessagesError() {
        const container = document.getElementById('recent-messages-list');
        if (container) {
            container.innerHTML = `
                <div class="text-center py-4 text-danger">
                    <i class="fas fa-exclamation-triangle fa-2x mb-2"></i>
                    <p>Failed to load recent messages</p>
                    <button class="btn btn-sm btn-outline-primary" onclick="dashboard.loadRecentMessages()">
                        Retry
                    </button>
                </div>
            `;
        }
    }

    /**
     * Load recent activity
     */
    async loadRecentActivity() {
        try {
            // Get recent invoices, customer activities, etc.
            const [invoicesResponse, customersResponse] = await Promise.all([
                fetch('/api/invoices/all_invoices', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
                        'Content-Type': 'application/json'
                    }
                }),
                fetch('/api/customers?limit=10', {
                    method: 'GET',
                    headers: {
                        'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                    }
                })
            ]);

            const activities = [];

            // Add recent invoices
            if (invoicesResponse.ok) {
                const invoices = await invoicesResponse.json();
                invoices.slice(0, 3).forEach(invoice => {
                    activities.push({
                        type: 'invoice',
                        title: `Invoice ${invoice.invoice_number} created`,
                        description: `For ${invoice.customer.name}`,
                        timestamp: invoice.created_at,
                        icon: 'fas fa-file-invoice-dollar',
                        color: 'primary'
                    });
                });
            }

            // Add recent customers
            if (customersResponse.ok) {
                const customers = await customersResponse.json();
                customers.slice(0, 2).forEach(customer => {
                    activities.push({
                        type: 'customer',
                        title: `New customer: ${customer.name}`,
                        description: customer.company_name || 'Individual customer',
                        timestamp: customer.created_at,
                        icon: 'fas fa-user-plus',
                        color: 'success'
                    });
                });
            }

            // Sort by timestamp
            activities.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));

            this.displayRecentActivity(activities.slice(0, 5));
        } catch (error) {
            console.error('Error loading recent activity:', error);
            this.displayRecentActivityError();
        }
    }

    /**
     * Display recent activity in the dashboard
     */
    displayRecentActivity(activities) {
        const container = document.getElementById('recent-activity-list');
        if (!container) return;

        if (activities.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4 text-muted">
                    <i class="fas fa-clock fa-2x mb-2"></i>
                    <p>No recent activity</p>
                </div>
            `;
            return;
        }

        const activitiesHTML = activities.map(activity => {
            const timeAgo = this.formatTimeAgo(new Date(activity.timestamp));
            
            return `
                <div class="activity-item d-flex align-items-start p-3 border-bottom">
                    <div class="activity-icon me-3">
                        <div class="bg-${activity.color} text-white rounded-circle d-flex align-items-center justify-content-center" 
                             style="width: 32px; height: 32px; font-size: 14px;">
                            <i class="${activity.icon}"></i>
                        </div>
                    </div>
                    <div class="flex-grow-1">
                        <h6 class="mb-1">${activity.title}</h6>
                        <p class="mb-1 text-muted small">${activity.description}</p>
                        <small class="text-muted">${timeAgo}</small>
                    </div>
                </div>
            `;
        }).join('');

        container.innerHTML = activitiesHTML;
    }

    /**
     * Display error state for recent activity
     */
    displayRecentActivityError() {
        const container = document.getElementById('recent-activity-list');
        if (container) {
            container.innerHTML = `
                <div class="text-center py-4 text-danger">
                    <i class="fas fa-exclamation-triangle fa-2x mb-2"></i>
                    <p>Failed to load recent activity</p>
                    <button class="btn btn-sm btn-outline-primary" onclick="dashboard.loadRecentActivity()">
                        Retry
                    </button>
                </div>
            `;
        }
    }

    /**
     * Setup auto-refresh for real-time updates
     */
    setupAutoRefresh() {
        // Refresh dashboard stats every 30 seconds
        this.refreshIntervals.stats = setInterval(() => {
            this.loadDashboardStats();
        }, 30000);

        // Refresh messages every 10 seconds
        this.refreshIntervals.messages = setInterval(() => {
            this.loadRecentMessages();
        }, 10000);

        // Refresh activity every 60 seconds
        this.refreshIntervals.activity = setInterval(() => {
            this.loadRecentActivity();
        }, 60000);
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Add click handlers for stat cards
        const statsCards = document.querySelectorAll('.stat-card');
        statsCards.forEach(card => {
            card.style.cursor = 'pointer';
            card.addEventListener('click', (e) => {
                const cardType = this.getCardType(card);
                this.handleStatCardClick(cardType);
            });
        });

        // Handle page visibility change for pause/resume auto-refresh
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                this.pauseAutoRefresh();
            } else {
                this.resumeAutoRefresh();
            }
        });
    }

    /**
     * Get card type from stat card element
     */
    getCardType(cardElement) {
        if (cardElement.querySelector('#total-customers')) return 'customers';
        if (cardElement.querySelector('#unread-messages')) return 'messages';
        if (cardElement.querySelector('#pending-invoices')) return 'invoices';
        if (cardElement.querySelector('#active-chats')) return 'chats';
        return null;
    }

    /**
     * Handle stat card clicks for navigation
     */
    handleStatCardClick(cardType) {
        switch (cardType) {
            case 'customers':
                window.location.href = '/customers';
                break;
            case 'messages':
                window.location.href = '/chats';
                break;
            case 'invoices':
                window.location.href = '/invoices';
                break;
            case 'chats':
                window.location.href = '/chats';
                break;
        }
    }

    /**
     * Animate number changes
     */
    animateNumber(element, targetNumber) {
        const currentNumber = parseInt(element.textContent) || 0;
        const increment = (targetNumber - currentNumber) / 20;
        let current = currentNumber;

        const timer = setInterval(() => {
            current += increment;
            if ((increment > 0 && current >= targetNumber) || 
                (increment < 0 && current <= targetNumber)) {
                element.textContent = targetNumber;
                clearInterval(timer);
            } else {
                element.textContent = Math.round(current);
            }
        }, 50);
    }

    /**
     * Format time ago string
     */
    formatTimeAgo(date) {
        const now = new Date();
        const diffInSeconds = Math.floor((now - date) / 1000);

        if (diffInSeconds < 60) {
            return 'Just now';
        } else if (diffInSeconds < 3600) {
            const minutes = Math.floor(diffInSeconds / 60);
            return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
        } else if (diffInSeconds < 86400) {
            const hours = Math.floor(diffInSeconds / 3600);
            return `${hours} hour${hours > 1 ? 's' : ''} ago`;
        } else if (diffInSeconds < 604800) {
            const days = Math.floor(diffInSeconds / 86400);
            return `${days} day${days > 1 ? 's' : ''} ago`;
        } else {
            return date.toLocaleDateString();
        }
    }

    /**
     * Pause auto-refresh when page is hidden
     */
    pauseAutoRefresh() {
        Object.values(this.refreshIntervals).forEach(interval => {
            clearInterval(interval);
        });
    }

    /**
     * Resume auto-refresh when page becomes visible
     */
    resumeAutoRefresh() {
        this.setupAutoRefresh();
    }

    /**
     * Show error toast
     */
    showError(message) {
        const toast = document.createElement('div');
        toast.className = 'toast align-items-center text-white bg-danger border-0';
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" 
                        data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        `;
        
        const toastContainer = document.querySelector('.toast-container');
        if (toastContainer) {
            toastContainer.appendChild(toast);
            const bsToast = new bootstrap.Toast(toast);
            bsToast.show();
        }
    }

    /**
     * Refresh all dashboard data manually
     */
    async refresh() {
        await this.loadDashboardStats();
        await this.loadRecentMessages();
        await this.loadRecentActivity();
    }

    /**
     * Cleanup intervals on page unload
     */
    cleanup() {
        Object.values(this.refreshIntervals).forEach(interval => {
            clearInterval(interval);
        });
    }
}

// Initialize dashboard when DOM is loaded
let dashboard;
document.addEventListener('DOMContentLoaded', () => {
    dashboard = new Dashboard();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (dashboard) {
        dashboard.cleanup();
    }
});

// Export for global access
window.dashboard = dashboard; 