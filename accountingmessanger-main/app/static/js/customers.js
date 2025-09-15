// Customers management JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the customers page
    if (window.location.pathname !== '/customers') {
        return;
    }
    
    console.log('Customers page initialized');
    
    // Elements
    const customersContainer = document.getElementById('customers-container');
    const loadingIndicator = document.getElementById('loading-indicator');
    const noCustomersMessage = document.getElementById('no-customers');
    const customerSearch = document.getElementById('customer-search');
    const addCustomerForm = document.getElementById('add-customer-form');
    const addCustomerSubmit = document.getElementById('add-customer-submit');
    const accountantSelectorContainer = document.getElementById('accountant-selector-container');
    
    // Admin-only UI elements
    const adminOnlyAddButton = document.getElementById('admin-only-add-button');
    const adminOnlyEmptyAddButton = document.getElementById('admin-only-empty-add-button');
    const adminOnlyDeleteButton = document.getElementById('admin-only-delete-button');
    const editCustomerBtn = document.getElementById('edit-customer-btn');
    
    // User data
    let currentUser = null;
    try {
        const userData = localStorage.getItem('user_data');
        if (userData) {
            currentUser = JSON.parse(userData);
        }
    } catch (error) {
        console.error('Error parsing user data:', error);
    }
    
    // Check if user is admin and configure UI accordingly
    const isAdmin = currentUser && currentUser.roles.some(role => role.name === 'admin');
    const isDemoUser = currentUser && currentUser.demo_session_id;
    
    // Show admin-only buttons if user is admin
    if (isAdmin) {
        if (adminOnlyAddButton) adminOnlyAddButton.style.display = 'block';
        if (adminOnlyEmptyAddButton) adminOnlyEmptyAddButton.style.display = 'block';
        if (adminOnlyDeleteButton) adminOnlyDeleteButton.style.display = 'block';
        if (editCustomerBtn) editCustomerBtn.style.display = 'inline-block';
    }
    
    // Initialize
    loadCustomers();
    setupEventListeners();
    
    // If admin, add accountant selector to the add customer form
    if (isAdmin) {
        addAccountantSelector();
    }
    
    // Add accountant selector to add customer form (admin only)
    async function addAccountantSelector() {
        try {
            // Create the accountant selector UI elements
            if (!accountantSelectorContainer) {
                // Create container if it doesn't exist
                const formGroups = addCustomerForm.querySelectorAll('.mb-3');
                const lastFormGroup = formGroups[formGroups.length - 1];
                
                const accountantDiv = document.createElement('div');
                accountantDiv.className = 'mb-3';
                accountantDiv.id = 'accountant-selector-container';
                accountantDiv.innerHTML = `
                    <label class="form-label">Assign Accountants</label>
                    <select class="form-select" id="accountant-select" multiple>
                        <option value="" disabled>Loading accountants...</option>
                    </select>
                    <div class="form-text">Hold Ctrl/Cmd to select multiple accountants</div>
                `;
                
                lastFormGroup.insertAdjacentElement('beforebegin', accountantDiv);
            }
            
            // Load accountants list
            const accessToken = localStorage.getItem('access_token');
            const response = await fetch('/api/customers/accountants/list', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const accountants = await response.json();
                populateAccountantSelector(accountants);
            }
        } catch (error) {
            console.error('Error setting up accountant selector:', error);
        }
    }
    
    // Populate accountant selector dropdown
    function populateAccountantSelector(accountants) {
        const accountantSelect = document.getElementById('accountant-select');
        if (!accountantSelect) return;
        
        // Clear existing options
        accountantSelect.innerHTML = '';
        
        // Add options for each accountant
        accountants.forEach(accountant => {
            const option = document.createElement('option');
            option.value = accountant.id;
            option.textContent = accountant.display_name;
            accountantSelect.appendChild(option);
        });
        
        // If current user is in the list, select them by default
        if (currentUser) {
            for (let i = 0; i < accountantSelect.options.length; i++) {
                if (parseInt(accountantSelect.options[i].value) === currentUser.id) {
                    accountantSelect.options[i].selected = true;
                    break;
                }
            }
        }
    }
    
    // Function to load all customers
    async function loadCustomers() {
        try {
            loadingIndicator.classList.remove('d-none');
            noCustomersMessage.classList.add('d-none');
            
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/customers', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const customers = await response.json();
                displayCustomers(customers);
            } else {
                console.error('Failed to load customers');
                loadingIndicator.classList.add('d-none');
                noCustomersMessage.classList.remove('d-none');
            }
        } catch (error) {
            console.error('Error loading customers:', error);
            loadingIndicator.classList.add('d-none');
            noCustomersMessage.classList.remove('d-none');
        }
    }
    
    // Display customers in the UI
    function displayCustomers(customers) {
        loadingIndicator.classList.add('d-none');
        
        // Clear the container (except the loading and no-customers elements)
        const elementsToKeep = [loadingIndicator, noCustomersMessage];
        Array.from(customersContainer.children).forEach(child => {
            if (!elementsToKeep.includes(child)) {
                child.remove();
            }
        });
        
        // Handle demo user restrictions
        if (isDemoUser) {
            if (customers.length >= 1) {
                // Demo user already has a customer, hide add buttons
                if (adminOnlyAddButton) adminOnlyAddButton.style.display = 'none';
                if (adminOnlyEmptyAddButton) adminOnlyEmptyAddButton.style.display = 'none';
                
                // Show demo restriction message
                const demoRestrictionMessage = document.createElement('div');
                demoRestrictionMessage.className = 'col-12 mb-4';
                demoRestrictionMessage.innerHTML = `
                    <div class="alert alert-info" role="alert">
                        <i class="fas fa-info-circle me-2"></i>
                        <strong>Demo Mode:</strong> You have reached the maximum limit of 1 customer profile. 
                        This restriction helps prevent database storage abuse. Contact support for additional customers.
                    </div>
                `;
                customersContainer.appendChild(demoRestrictionMessage);
            }
        }
        
        if (customers.length === 0) {
            noCustomersMessage.classList.remove('d-none');
            return;
        }
        
        // Create customer cards
        customers.forEach(customer => {
            const customerCard = createCustomerCard(customer);
            customersContainer.appendChild(customerCard);
        });
    }
    
    // Create a card element for a customer
    function createCustomerCard(customer) {
        const col = document.createElement('div');
        col.className = 'col-md-6 col-lg-4 mb-4';
        col.dataset.customerId = customer.id;
        col.dataset.status = customer.is_active ? 'active' : 'inactive';
        
        const accountantsList = customer.accountants.map(a => 
            `<span class="badge bg-secondary me-1">${a.first_name && a.last_name ? `${a.first_name} ${a.last_name}` : a.username}</span>`
        ).join('');
        
        // Create the telegram status indicator
        const telegramStatusDot = customer.telegram_linked ? 
            '<span class="badge rounded-pill bg-success me-1" title="Connected to Telegram"><i class="fas fa-check-circle"></i></span>' : 
            '<span class="badge rounded-pill bg-secondary me-1" title="Not connected to Telegram"><i class="fas fa-times-circle"></i></span>';
        
        // Determine if the current user is an admin (for showing edit/delete buttons)
        const isAdmin = currentUser && currentUser.roles.some(role => role.name === 'admin');
        
        col.innerHTML = `
            <div class="card h-100 ${customer.is_active ? '' : 'border-secondary bg-light'}">
                <div class="card-body d-flex flex-column">
                    <div class="d-flex justify-content-between align-items-center mb-3">
                        <h5 class="card-title mb-0 text-truncate">${customer.name}</h5>
                        <span class="badge ${customer.is_active ? 'bg-success' : 'bg-secondary'}">
                            ${customer.is_active ? 'Active' : 'Inactive'}
                        </span>
                    </div>
                    
                    <div class="card-text mb-3">
                        ${customer.email ? `<p class="mb-1 d-flex"><i class="fas fa-envelope me-2 text-muted"></i><span>${customer.email}</span></p>` : ''}
                        ${customer.telegram_username ? 
                            `<p class="mb-1 d-flex align-items-center">
                                <i class="fab fa-telegram me-2 text-muted"></i>
                                <span>@${customer.telegram_username}</span>
                                <span class="ms-2">${telegramStatusDot}</span>
                            </p>` : ''}
                    </div>
                    
                    <div class="mb-3">
                        <p class="mb-1 text-muted">Assigned to:</p>
                        <div class="d-flex flex-wrap">
                            ${customer.accountants.length > 0 ? accountantsList : '<span class="text-muted">No accountants assigned</span>'}
                        </div>
                    </div>
                    
                    <div class="mt-auto">
                        <div class="d-grid gap-2">
                            <div class="d-flex gap-2 mb-2">
                                <button class="btn btn-outline-primary flex-grow-1 view-customer-btn" data-customer-id="${customer.id}">
                                    <i class="fas fa-eye me-1"></i> View Details
                                </button>
                                <a href="/customers/${customer.id}/chat" class="btn btn-outline-info flex-grow-1">
                                    <i class="fas fa-comments me-1"></i> Chat
                                </a>
                            </div>
                            ${isAdmin ? `
                            <div class="d-flex gap-2">
                                <button class="btn btn-outline-secondary flex-grow-1 edit-customer-btn" data-customer-id="${customer.id}">
                                    <i class="fas fa-edit me-1"></i> Edit
                                </button>
                                <button class="btn btn-outline-danger flex-grow-1 delete-customer-btn" data-customer-id="${customer.id}">
                                    <i class="fas fa-trash me-1"></i> Delete
                                </button>
                            </div>
                            ` : ''}
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        return col;
    }
    
    // Set up event listeners
    function setupEventListeners() {
        // Check if user is admin
        const isAdmin = currentUser && currentUser.roles.some(role => role.name === 'admin');
        
        // Add customer form submission (admin only, but with demo user restrictions)
        if (isAdmin && addCustomerSubmit) {
            addCustomerSubmit.addEventListener('click', createCustomer);
        }
        
        // Customer search
        if (customerSearch) {
            customerSearch.addEventListener('input', filterCustomers);
        }
        
        // Status filter buttons
        const filterButtons = document.querySelectorAll('[data-filter]');
        filterButtons.forEach(button => {
            button.addEventListener('click', function() {
                // Toggle active class
                filterButtons.forEach(btn => btn.classList.remove('active'));
                this.classList.add('active');
                
                // Filter customers
                const filterValue = this.dataset.filter;
                filterCustomersByStatus(filterValue);
            });
        });
        
        // Customer action buttons (using event delegation)
        customersContainer.addEventListener('click', function(e) {
            // View customer details
            if (e.target.closest('.view-customer-btn')) {
                const customerId = e.target.closest('.view-customer-btn').dataset.customerId;
                viewCustomerDetails(customerId);
            }
            
            // Admin-only actions
            if (isAdmin) {
                // Edit customer (admin only)
                if (e.target.closest('.edit-customer-btn')) {
                    const customerId = e.target.closest('.edit-customer-btn').dataset.customerId;
                    openEditCustomerModal(customerId);
                }
                
                // Delete customer (admin only)
                if (e.target.closest('.delete-customer-btn')) {
                    const customerId = e.target.closest('.delete-customer-btn').dataset.customerId;
                    confirmDeleteCustomer(customerId);
                }
            }
        });
        
        // Edit customer button in details modal (admin only)
        const detailsEditButton = document.getElementById('edit-customer-btn');
        if (isAdmin && detailsEditButton) {
            detailsEditButton.addEventListener('click', function() {
                const customerDetailsModal = bootstrap.Modal.getInstance(document.getElementById('customerDetailsModal'));
                if (customerDetailsModal) {
                    customerDetailsModal.hide();
                }
                
                const customerId = this.dataset.customerId;
                if (customerId) {
                    openEditCustomerModal(customerId);
                }
            });
        }
        
        // Chat button in details modal
        const chatButton = document.getElementById('chat-with-customer-btn');
        if (chatButton) {
            chatButton.style.display = 'inline-block';
            chatButton.addEventListener('click', function() {
                const customerId = this.dataset.customerId;
                if (customerId) {
                    window.location.href = `/customers/${customerId}/chat`;
                }
            });
        }
        
        // Delete customer button in details modal (admin only)
        const detailsDeleteButton = document.getElementById('delete-customer-btn');
        if (isAdmin && detailsDeleteButton) {
            detailsDeleteButton.addEventListener('click', function() {
                const customerId = this.dataset.customerId;
                if (customerId) {
                    confirmDeleteCustomer(customerId);
                }
            });
        }
        
        // Edit customer form submission (admin only)
        const editCustomerSubmit = document.getElementById('edit-customer-submit');
        if (isAdmin && editCustomerSubmit) {
            editCustomerSubmit.addEventListener('click', updateCustomer);
        }
    }
    
    // Filter customers by search term
    function filterCustomers() {
        const searchTerm = customerSearch.value.toLowerCase();
        const customerCards = customersContainer.querySelectorAll('.col-md-6');
        
        customerCards.forEach(card => {
            const cardText = card.textContent.toLowerCase();
            if (cardText.includes(searchTerm)) {
                card.style.display = 'block';
            } else {
                card.style.display = 'none';
            }
        });
    }
    
    // Filter customers by status
    function filterCustomersByStatus(statusFilter) {
        const customerCards = customersContainer.querySelectorAll('.col-md-6');
        
        customerCards.forEach(card => {
            if (statusFilter === 'all' || 
                (statusFilter === 'active' && card.dataset.status === 'active') ||
                (statusFilter === 'inactive' && card.dataset.status === 'inactive')) {
                card.style.display = 'block';
            } else {
                card.style.display = 'none';
            }
        });
    }
    
    // Create a new customer
    async function createCustomer() {
        try {
            const formData = new FormData(addCustomerForm);
            
            // Prepare request data
            const customerData = {
                name: formData.get('name'),
                email: formData.get('email'),
                phone: formData.get('phone'),
                company_name: formData.get('company_name'),
                telegram_username: formData.get('telegram_username'),
                tax_id: formData.get('tax_id'),
                registration_number: formData.get('registration_number'),
                address: formData.get('address'),
                notes: formData.get('notes'),
                is_active: formData.get('is_active') === 'on'
            };
            
            // Add accountant IDs if admin
            if (currentUser && currentUser.roles.some(role => role.name === 'admin')) {
                const accountantSelect = document.getElementById('accountant-select');
                if (accountantSelect) {
                    const selectedOptions = Array.from(accountantSelect.selectedOptions);
                    customerData.accountant_ids = selectedOptions.map(option => parseInt(option.value));
                }
            }
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/customers', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(customerData)
            });
            
            if (response.ok) {
                // Close modal and reload customers
                const modalElement = document.getElementById('addCustomerModal');
                const modal = bootstrap.Modal.getInstance(modalElement) || new bootstrap.Modal(modalElement);
                modal.hide();
                
                // Ensure backdrop is removed and body classes are cleaned up
                setTimeout(() => {
                    // Remove any lingering backdrops
                    const backdrops = document.querySelectorAll('.modal-backdrop');
                    backdrops.forEach(backdrop => backdrop.remove());
                    
                    // Remove modal-open class from body
                    document.body.classList.remove('modal-open');
                    document.body.style.removeProperty('overflow');
                    document.body.style.removeProperty('padding-right');
                }, 100);
                
                // Reset form
                addCustomerForm.reset();
                
                // Reload customers
                loadCustomers();
            } else {
                const errorData = await response.json();
                if (response.status === 403 && errorData.detail && errorData.detail.includes('Demo users are limited')) {
                    // Show a more user-friendly message for demo restrictions
                    showToast('Demo users are limited to creating only one customer profile. This helps prevent database storage abuse.', 'warning');
                } else {
                    showToast(`Error creating customer: ${errorData.detail}`, 'error');
                }
            }
        } catch (error) {
            console.error('Error creating customer:', error);
            showToast('Failed to create customer. Please try again.', 'error');
        }
    }
    
    // View customer details in a modal
    function viewCustomerDetails(customerId) {
        // Create modal if it doesn't exist
        if (!document.getElementById('customerDetailsModal')) {
            console.error('Customer details modal not found');
            return;
        }
        
        // Set the customer ID for the edit, delete, and chat buttons
        const editButton = document.getElementById('edit-customer-btn');
        const deleteButton = document.getElementById('delete-customer-btn');
        const chatButton = document.getElementById('chat-with-customer-btn');
        
        if (editButton) {
            editButton.dataset.customerId = customerId;
        }
        
        if (deleteButton) {
            deleteButton.dataset.customerId = customerId;
        }
        
        if (chatButton) {
            chatButton.dataset.customerId = customerId;
        }
        
        // Load customer details
        fetchAndDisplayCustomerDetails(customerId);
        
        // Show the modal
        const detailsModal = new bootstrap.Modal(document.getElementById('customerDetailsModal'));
        detailsModal.show();
    }
    
    // Fetch and display customer details
    async function fetchAndDisplayCustomerDetails(customerId) {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/customers/${customerId}`, {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const customer = await response.json();
                
                // Set customer details in the modal
                document.getElementById('detail-name').textContent = customer.name;
                document.getElementById('detail-email').textContent = customer.email || '-';
                document.getElementById('detail-phone').textContent = customer.phone || '-';
                document.getElementById('detail-company').textContent = customer.company_name || '-';
                document.getElementById('detail-telegram').textContent = customer.telegram_username ? `@${customer.telegram_username}` : '-';
                document.getElementById('detail-tax-id').textContent = customer.tax_id || '-';
                document.getElementById('detail-reg-number').textContent = customer.registration_number || '-';
                document.getElementById('detail-address').textContent = customer.address || '-';
                document.getElementById('detail-notes').textContent = customer.notes || '-';
                
                // Show the telegram token
                const telegramTokenEl = document.getElementById('detail-telegram-token');
                if (telegramTokenEl) {
                    telegramTokenEl.textContent = customer.telegram_bot_token || 'No token generated';
                }
                
                // Show the telegram status
                const telegramStatusEl = document.getElementById('detail-telegram-status');
                if (telegramStatusEl) {
                    if (customer.telegram_linked) {
                        telegramStatusEl.innerHTML = '<span class="badge bg-success">Connected</span>';
                    } else {
                        telegramStatusEl.innerHTML = '<span class="badge bg-secondary">Not Connected</span>';
                    }
                }
                
                // Set status badge color
                const statusBadge = document.getElementById('detail-status');
                statusBadge.textContent = customer.is_active ? 'Active' : 'Inactive';
                statusBadge.className = `badge ${customer.is_active ? 'bg-success' : 'bg-secondary'} fs-6`;
                
                // Set accountants list
                const accountantsList = customer.accountants.map(a => 
                    `<span class="badge bg-secondary me-1">${a.first_name && a.last_name ? `${a.first_name} ${a.last_name}` : a.username}</span>`
                ).join('');
                
                // Show the accountants section if there are any assigned
                if (customer.accountants.length > 0) {
                    document.getElementById('detail-accountants-section').innerHTML = `
                        <div>
                            <h6 class="text-muted">Assigned Accountants</h6>
                            <div>${accountantsList}</div>
                        </div>
                    `;
                } else {
                    document.getElementById('detail-accountants-section').innerHTML = `
                        <div>
                            <h6 class="text-muted">Assigned Accountants</h6>
                            <div><em>No accountants assigned</em></div>
                        </div>
                    `;
                }
            } else {
                const errorData = await response.json();
                console.error('Error loading customer details:', errorData);
                alert(`Error loading customer details: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error loading customer details:', error);
            alert('Failed to load customer details. Please try again.');
        }
    }
    
    // Create edit customer modal if it doesn't exist
    function createEditCustomerModal() {
        if (document.getElementById('editCustomerModal')) {
            return;
        }
        
        // Check if user is admin
        const isAdmin = currentUser && currentUser.roles.some(role => role.name === 'admin');
        
        const modalHtml = `
            <div class="modal fade" id="editCustomerModal" tabindex="-1" aria-labelledby="editCustomerModalLabel" aria-hidden="true">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title" id="editCustomerModalLabel">Edit Customer</h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body">
                            <form id="edit-customer-form">
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-name" class="form-label">Name*</label>
                                        <input type="text" class="form-control" id="edit-customer-name" name="name" required>
                                    </div>
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-email" class="form-label">Email*</label>
                                        <input type="email" class="form-control" id="edit-customer-email" name="email" required>
                                    </div>
                                </div>
                                
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-phone" class="form-label">Phone</label>
                                        <input type="tel" class="form-control" id="edit-customer-phone" name="phone">
                                    </div>
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-telegram" class="form-label">Telegram Username</label>
                                        <div class="input-group">
                                            <span class="input-group-text">@</span>
                                            <input type="text" class="form-control" id="edit-customer-telegram" name="telegram_username">
                                        </div>
                                    </div>
                                </div>
                                
                                <div class="row">
                                    <div class="${isAdmin ? 'col-md-8' : 'col-md-12'} mb-3">
                                        <label for="edit-customer-telegram-token" class="form-label">Telegram Bot Token</label>
                                        <div class="input-group">
                                            <input type="text" class="form-control" id="edit-customer-telegram-token" name="telegram_bot_token" readonly>
                                            ${isAdmin ? `
                                            <button class="btn btn-outline-secondary" type="button" id="regenerate-token-btn">
                                                <i class="fas fa-sync-alt me-1"></i> Regenerate
                                            </button>
                                            ` : ''}
                                        </div>
                                        <small class="text-muted">This token is used to connect the customer's Telegram account to the bot.</small>
                                    </div>
                                    ${isAdmin ? `
                                    <div class="col-md-4 mb-3">
                                        <label for="edit-customer-telegram-linked" class="form-label">Telegram Status</label>
                                        <div class="form-control bg-light">
                                            <span id="edit-customer-telegram-linked-status"></span>
                                        </div>
                                    </div>
                                    ` : ''}
                                </div>
                                
                                <div class="mb-3">
                                    <label for="edit-customer-company" class="form-label">Company Name</label>
                                    <input type="text" class="form-control" id="edit-customer-company" name="company_name">
                                </div>
                                
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-tax-id" class="form-label">Tax ID</label>
                                        <input type="text" class="form-control" id="edit-customer-tax-id" name="tax_id">
                                    </div>
                                    <div class="col-md-6 mb-3">
                                        <label for="edit-customer-reg-number" class="form-label">Registration Number</label>
                                        <input type="text" class="form-control" id="edit-customer-reg-number" name="registration_number">
                                    </div>
                                </div>
                                
                                <div class="mb-3">
                                    <label for="edit-customer-address" class="form-label">Address</label>
                                    <textarea class="form-control" id="edit-customer-address" name="address" rows="3"></textarea>
                                </div>
                                
                                <div class="mb-3">
                                    <label for="edit-customer-notes" class="form-label">Notes</label>
                                    <textarea class="form-control" id="edit-customer-notes" name="notes" rows="3"></textarea>
                                </div>
                                
                                ${isAdmin ? `
                                <div class="mb-3" id="edit-accountant-selector-container">
                                    <label class="form-label">Assign Accountants</label>
                                    <select class="form-select" id="edit-accountant-select" multiple>
                                        <option value="" disabled>Loading accountants...</option>
                                    </select>
                                    <div class="form-text">Hold Ctrl/Cmd to select multiple accountants</div>
                                </div>
                                ` : ''}
                                
                                <div class="mb-3">
                                    <div class="form-check">
                                        <input class="form-check-input" type="checkbox" id="edit-customer-active" name="is_active">
                                        <label class="form-check-label" for="edit-customer-active">
                                            Active Customer
                                        </label>
                                    </div>
                                </div>
                            </form>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancel</button>
                            <button type="button" class="btn btn-primary" id="edit-customer-submit">Save Changes</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        // Add event listener for edit button
        document.getElementById('edit-customer-submit').addEventListener('click', updateCustomer);
        
        // Add event listener for regenerate token button (only for admin)
        if (isAdmin) {
            const regenerateTokenBtn = document.getElementById('regenerate-token-btn');
            if (regenerateTokenBtn) {
                regenerateTokenBtn.addEventListener('click', regenerateTelegramToken);
            }
        }
    }
    
    // Open the edit customer modal with customer data
    async function openEditCustomerModal(customerId) {
        // Create modal if it doesn't exist
        createEditCustomerModal();
        
        try {
            const accessToken = localStorage.getItem('access_token');
            
            // First load customer data
            const response = await fetch(`/api/customers/${customerId}`, {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const customer = await response.json();
                
                // Fill the edit form with customer data
                const editForm = document.getElementById('edit-customer-form');
                editForm.dataset.customerId = customer.id;
                
                document.getElementById('edit-customer-name').value = customer.name;
                document.getElementById('edit-customer-email').value = customer.email || '';
                document.getElementById('edit-customer-phone').value = customer.phone || '';
                document.getElementById('edit-customer-telegram').value = customer.telegram_username || '';
                document.getElementById('edit-customer-company').value = customer.company_name || '';
                document.getElementById('edit-customer-tax-id').value = customer.tax_id || '';
                document.getElementById('edit-customer-reg-number').value = customer.registration_number || '';
                document.getElementById('edit-customer-address').value = customer.address || '';
                document.getElementById('edit-customer-notes').value = customer.notes || '';
                document.getElementById('edit-customer-active').checked = customer.is_active;
                
                // Populate telegram token and status
                const tokenField = document.getElementById('edit-customer-telegram-token');
                if (tokenField) {
                    tokenField.value = customer.telegram_bot_token || 'No token generated';
                }
                
                const telegramStatusEl = document.getElementById('edit-customer-telegram-linked-status');
                if (telegramStatusEl) {
                    if (customer.telegram_linked) {
                        telegramStatusEl.innerHTML = '<span class="badge bg-success">Connected</span>';
                    } else {
                        telegramStatusEl.innerHTML = '<span class="badge bg-secondary">Not Connected</span>';
                    }
                }
                
                // If admin, load accountants and set selections
                if (currentUser && currentUser.roles.some(role => role.name === 'admin')) {
                    const accountantsResponse = await fetch('/api/customers/accountants/list', {
                        method: 'GET',
                        headers: {
                            'Authorization': `Bearer ${accessToken}`
                        }
                    });
                    
                    if (accountantsResponse.ok) {
                        const accountants = await accountantsResponse.json();
                        const accountantSelect = document.getElementById('edit-accountant-select');
                        
                        // Clear existing options
                        accountantSelect.innerHTML = '';
                        
                        // Add options for each accountant
                        accountants.forEach(accountant => {
                            const option = document.createElement('option');
                            option.value = accountant.id;
                            option.textContent = accountant.display_name;
                            
                            // Check if this accountant is assigned to the customer
                            const isAssigned = customer.accountants.some(a => a.id === accountant.id);
                            if (isAssigned) {
                                option.selected = true;
                            }
                            
                            accountantSelect.appendChild(option);
                        });
                    }
                }
                
                // Show the modal
                const editModal = new bootstrap.Modal(document.getElementById('editCustomerModal'));
                editModal.show();
            } else {
                console.error('Failed to load customer data');
                alert('Failed to load customer data');
            }
        } catch (error) {
            console.error('Error loading customer data:', error);
            alert('Failed to load customer data');
        }
    }
    
    // Update a customer
    async function updateCustomer() {
        try {
            const editForm = document.getElementById('edit-customer-form');
            const customerId = editForm.dataset.customerId;
            
            // Prepare request data
            const customerData = {
                name: document.getElementById('edit-customer-name').value,
                email: document.getElementById('edit-customer-email').value,
                phone: document.getElementById('edit-customer-phone').value,
                company_name: document.getElementById('edit-customer-company').value,
                telegram_username: document.getElementById('edit-customer-telegram').value,
                tax_id: document.getElementById('edit-customer-tax-id').value,
                registration_number: document.getElementById('edit-customer-reg-number').value,
                address: document.getElementById('edit-customer-address').value,
                notes: document.getElementById('edit-customer-notes').value,
                is_active: document.getElementById('edit-customer-active').checked
            };
            
            // Add accountant IDs if admin
            if (currentUser && currentUser.roles.some(role => role.name === 'admin')) {
                const accountantSelect = document.getElementById('edit-accountant-select');
                if (accountantSelect) {
                    const selectedOptions = Array.from(accountantSelect.selectedOptions);
                    customerData.accountant_ids = selectedOptions.map(option => parseInt(option.value));
                }
            }
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/customers/${customerId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(customerData)
            });
            
            if (response.ok) {
                // Close modal and reload customers
                const modalElement = document.getElementById('editCustomerModal');
                const modal = bootstrap.Modal.getInstance(modalElement) || new bootstrap.Modal(modalElement);
                modal.hide();
                
                // Ensure backdrop is removed and body classes are cleaned up
                setTimeout(() => {
                    // Remove any lingering backdrops
                    const backdrops = document.querySelectorAll('.modal-backdrop');
                    backdrops.forEach(backdrop => backdrop.remove());
                    
                    // Remove modal-open class from body
                    document.body.classList.remove('modal-open');
                    document.body.style.removeProperty('overflow');
                    document.body.style.removeProperty('padding-right');
                }, 100);
                
                // Reload customers
                loadCustomers();
            } else {
                const errorData = await response.json();
                alert(`Error updating customer: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error updating customer:', error);
            alert('Failed to update customer. Please try again.');
        }
    }
    
    // Confirm customer deletion
    function confirmDeleteCustomer(customerId) {
        if (confirm('Are you sure you want to delete this customer? This action cannot be undone.')) {
            deleteCustomer(customerId);
        }
    }
    
    // Delete a customer
    async function deleteCustomer(customerId) {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/customers/${customerId}`, {
                method: 'DELETE',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                // Remove customer card from UI
                const customerCard = document.querySelector(`.col-md-6[data-customer-id="${customerId}"]`);
                if (customerCard) {
                    customerCard.remove();
                }
                
                // Check if we have any customers left
                if (customersContainer.querySelectorAll('.col-md-6').length === 0) {
                    noCustomersMessage.classList.remove('d-none');
                }
            } else {
                const errorData = await response.json();
                alert(`Error deleting customer: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error deleting customer:', error);
            alert('Failed to delete customer. Please try again.');
        }
    }

    // Regenerate the telegram token for a customer
    async function regenerateTelegramToken() {
        try {
            const editForm = document.getElementById('edit-customer-form');
            const customerId = editForm.dataset.customerId;
            
            if (!customerId) {
                console.error('No customer ID found');
                return;
            }
            
            // Confirm with the user
            if (!confirm('Are you sure you want to regenerate the Telegram token? This will invalidate the current token.')) {
                return;
            }
            
            const accessToken = localStorage.getItem('access_token');
            
            // Call the API to regenerate the token
            const response = await fetch(`/api/customers/${customerId}/regenerate-token`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const customer = await response.json();
                
                // Update the token field
                const tokenField = document.getElementById('edit-customer-telegram-token');
                if (tokenField) {
                    tokenField.value = customer.telegram_bot_token;
                }
                
                // Show success message
                showToast('Token regenerated successfully', 'success');
            } else {
                const errorData = await response.json();
                console.error('Failed to regenerate token:', errorData.detail);
                alert(`Error: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error regenerating token:', error);
            alert('Failed to regenerate token');
        }
    }

    // Utility function to show a toast notification
    function showToast(message, type = 'info') {
        // Create toast container if it doesn't exist
        let toastContainer = document.querySelector('.toast-container');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.className = 'toast-container position-fixed bottom-0 end-0 p-3';
            document.body.appendChild(toastContainer);
        }
        
        // Create a unique ID for the toast
        const toastId = 'toast-' + Date.now();
        
        // Create toast HTML
        const toastHtml = `
            <div id="${toastId}" class="toast" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="toast-header">
                    <div class="rounded me-2 bg-${type}" style="width: 20px; height: 20px;"></div>
                    <strong class="me-auto">Notification</strong>
                    <button type="button" class="btn-close" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
                <div class="toast-body">
                    ${message}
                </div>
            </div>
        `;
        
        // Append toast to container
        toastContainer.insertAdjacentHTML('beforeend', toastHtml);
        
        // Initialize and show the toast
        const toastElement = document.getElementById(toastId);
        const toast = new bootstrap.Toast(toastElement, { autohide: true, delay: 5000 });
        toast.show();
        
        // Remove toast after it's hidden
        toastElement.addEventListener('hidden.bs.toast', function() {
            toastElement.remove();
        });
    }
}); 