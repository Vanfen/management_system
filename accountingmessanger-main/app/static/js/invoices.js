// Global variables
let customers = [];
let invoices = [];

// Initialize when document is ready
document.addEventListener('DOMContentLoaded', async function() {
    loadCustomers();
    loadInvoices();
    setupEventListeners();
    await initializeChatButtons();
});

// Setup event listeners
function setupEventListeners() {
    // Customer selection change
    document.getElementById('customerSelect').addEventListener('change', handleCustomerSelection);
    
    // Search input
    document.getElementById('invoice-search').addEventListener('input', debounce(handleSearch, 300));
    
    // Status filter
    document.getElementById('status-filter').addEventListener('change', handleStatusFilter);
    
    // Customer filter
    document.getElementById('customer-filter').addEventListener('change', handleCustomerFilter);
    
    // Set today's date as default for issue date
    document.getElementById('issueDate').valueAsDate = new Date();
    
    // Set due date to 30 days from today
    const dueDate = new Date();
    dueDate.setDate(dueDate.getDate() + 30);
    document.getElementById('dueDate').valueAsDate = dueDate;
    
    // Add event listener for modal show to reset title and button for create mode
    document.getElementById('createInvoiceModal').addEventListener('show.bs.modal', function() {
        // Only reset if not in edit mode
        if (!this.dataset.mode || this.dataset.mode !== 'edit') {
            // Reset modal title and button text
            document.getElementById('createInvoiceModalLabel').textContent = 'Create New Invoice';
            const submitButton = this.querySelector('.btn-primary');
            submitButton.textContent = 'Create Invoice';
            
            // Reset form data
            const form = document.getElementById('createInvoiceForm');
            form.reset();
            
            // Hide customer info and invoice details sections
            document.getElementById('customerInfo').style.display = 'none';
            document.getElementById('invoiceDetails').style.display = 'none';
            
            // Clear invoice items
            const itemsContainer = document.getElementById('invoiceItems');
            itemsContainer.innerHTML = '';
            
            // Add one empty item for new invoice
            addItem();
            
            // Reset customer select
            document.getElementById('customerSelect').value = '';
            
            // Set default dates
            document.getElementById('issueDate').valueAsDate = new Date();
            const dueDate = new Date();
            dueDate.setDate(dueDate.getDate() + 30);
            document.getElementById('dueDate').valueAsDate = dueDate;
            
            // Clear any edit mode flags
            delete this.dataset.mode;
            delete this.dataset.invoiceId;
        }
    });
    
    // Add event listener for modal close button and escape key to reset form
    document.getElementById('createInvoiceModal').addEventListener('hide.bs.modal', function() {
        // Only reset if we're not in the middle of a save operation
        if (!this.dataset.saving) {
            // Reset form and mode
            const form = document.getElementById('createInvoiceForm');
            form.reset();
            document.getElementById('customerInfo').style.display = 'none';
            document.getElementById('invoiceDetails').style.display = 'none';
            delete this.dataset.mode;
            delete this.dataset.invoiceId;
            
            // Reset modal title and button text to create mode
            document.getElementById('createInvoiceModalLabel').textContent = 'Create New Invoice';
            const submitButton = this.querySelector('.btn-primary');
            submitButton.textContent = 'Create Invoice';
            
            // Clear invoice items and add one empty item
            const itemsContainer = document.getElementById('invoiceItems');
            itemsContainer.innerHTML = '';
            addItem();
            
            // Reset customer select
            document.getElementById('customerSelect').value = '';
            
            // Set default dates
            document.getElementById('issueDate').valueAsDate = new Date();
            const dueDate = new Date();
            dueDate.setDate(dueDate.getDate() + 30);
            document.getElementById('dueDate').valueAsDate = dueDate;
        }
    });
}

// Load available customers
async function loadCustomers() {
    try {
        const response = await fetch('/api/customers/available', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        if (!response.ok) throw new Error('Failed to load customers');
        
        customers = await response.json();
        populateCustomerSelects();
    } catch (error) {
        console.error('Error loading customers:', error);
        showToast('Failed to load customers', 'danger');
    }
}

// Populate customer selects in both modal and filter
function populateCustomerSelects() {
    const modalSelect = document.getElementById('customerSelect');
    const filterSelect = document.getElementById('customer-filter');
    
    // Clear existing options except the first one
    while (modalSelect.options.length > 1) modalSelect.remove(1);
    while (filterSelect.options.length > 1) filterSelect.remove(1);
    
    customers.forEach(customer => {
        const option = document.createElement('option');
        option.value = customer.id;
        option.textContent = `${customer.name} (${customer.company_name || 'Individual'})`;
        
        // Clone for filter select
        const filterOption = option.cloneNode(true);
        
        modalSelect.appendChild(option);
        filterSelect.appendChild(filterOption);
    });
}

// Handle customer selection
function handleCustomerSelection(e) {
    const customerId = e.target.value;
    const customerInfo = document.getElementById('customerInfo');
    const invoiceDetails = document.getElementById('invoiceDetails');
    
    if (customerId) {
        const customer = customers.find(c => c.id === parseInt(customerId));
        if (customer) {
            populateCustomerInfo(customer);
            customerInfo.style.display = 'block';
            invoiceDetails.style.display = 'block';
        }
    } else {
        customerInfo.style.display = 'none';
        invoiceDetails.style.display = 'none';
    }
}

// Populate customer information
function populateCustomerInfo(customer) {
    document.getElementById('customerEmail').value = customer.email || '';
    document.getElementById('customerPhone').value = customer.phone || '';
    document.getElementById('companyName').value = customer.company_name || '';
    document.getElementById('taxId').value = customer.tax_id || '';
    document.getElementById('registrationNumber').value = customer.registration_number || '';
    document.getElementById('address').value = customer.address || '';
}

// Add new invoice item
function addItem() {
    const itemsContainer = document.getElementById('invoiceItems');
    const newItem = document.createElement('div');
    newItem.className = 'invoice-item mb-3';
    newItem.innerHTML = `
        <div class="row">
            <div class="col-md-4">
                <input type="text" class="form-control" placeholder="Description" required>
            </div>
            <div class="col-md-2">
                <input type="number" class="form-control" placeholder="Quantity" min="0" step="0.01" required>
            </div>
            <div class="col-md-2">
                <input type="number" class="form-control" placeholder="Unit Price" min="0" step="0.01" required>
            </div>
            <div class="col-md-2">
                <input type="number" class="form-control" placeholder="Tax Rate %" min="0" max="100" step="0.01">
            </div>
            <div class="col-md-2">
                <button type="button" class="btn btn-danger btn-sm" onclick="removeItem(this)">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        </div>
    `;
    itemsContainer.appendChild(newItem);
}

// Remove invoice item
function removeItem(button) {
    button.closest('.invoice-item').remove();
}

// Edit Invoice Functions
async function editInvoice(invoiceId) {
    try {
        const response = await fetch(`/api/invoices/get_invoice/${invoiceId}`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (!response.ok) throw new Error('Failed to load invoice');
        
        const invoice = await response.json();
        console.log(invoice);
        // Set edit mode flag
        document.getElementById('createInvoiceModal').dataset.mode = 'edit';
        document.getElementById('createInvoiceModal').dataset.invoiceId = invoiceId;
        
        // Update modal title and button text for edit mode
        document.getElementById('createInvoiceModalLabel').textContent = 'Edit the invoice';
        const submitButton = document.querySelector('#createInvoiceModal .btn-primary');
        submitButton.textContent = 'Save changes';
        
        // Populate customer information
        document.getElementById('customerSelect').value = invoice.customer_id;
        document.getElementById('customerInfo').style.display = 'block';
        //document.getElementById('customerName').value = invoice.customer.name;
        document.getElementById('companyName').value = invoice.customer.company_name || '';
        //document.getElementById('email').value = invoice.customer.email;
        document.getElementById('customerPhone').value = invoice.customer.phone || '';
        document.getElementById('taxId').value = invoice.customer.tax_id || '';
        document.getElementById('registrationNumber').value = invoice.customer.registration_number || '';
        document.getElementById('address').value = invoice.customer.address || '';
        
        // Populate invoice details
        document.getElementById('invoiceDetails').style.display = 'block';
        document.getElementById('invoiceNumber').value = invoice.invoice_number;
        document.getElementById('currency').value = invoice.currency;
        document.getElementById('issueDate').value = formatDateForInput(invoice.issue_date);
        document.getElementById('dueDate').value = formatDateForInput(invoice.due_date);
        document.getElementById('notes').value = invoice.notes || '';
        
        // Populate items
        const itemsContainer = document.getElementById('invoiceItems');
        itemsContainer.innerHTML = '';
        invoice.items.forEach((item, index) => {
            addItem();
            const itemDiv = itemsContainer.lastElementChild;
            const inputs = itemDiv.querySelectorAll('input');
            inputs[0].value = item.description;
            inputs[1].value = item.quantity;
            inputs[2].value = item.unit_price;
            inputs[3].value = item.tax_rate || 0;
        });
        
        // Show modal
        const modal = new bootstrap.Modal(document.getElementById('createInvoiceModal'));
        modal.show();
        
    } catch (error) {
        console.error('Error loading invoice for edit:', error);
        showToast('Failed to load invoice for editing', 'danger');
    }
}

// Modify createInvoice function to handle both create and edit modes
async function createInvoice() {
    const form = document.getElementById('createInvoiceForm');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }

    const customerId = document.getElementById('customerSelect').value;
    if (!customerId) {
        showToast('Please select a customer', 'warning');
        return;
    }

    // Collect items data
    const items = [];
    document.querySelectorAll('.invoice-item').forEach(item => {
        const inputs = item.querySelectorAll('input');
        items.push({
            description: inputs[0].value,
            quantity: parseFloat(inputs[1].value),
            unit_price: parseFloat(inputs[2].value),
            tax_rate: inputs[3].value ? parseFloat(inputs[3].value) : 0
        });
    });

    const invoiceData = {
        customer_id: parseInt(customerId),
        invoice_number: document.getElementById('invoiceNumber').value,
        issue_date: document.getElementById('issueDate').value,
        due_date: document.getElementById('dueDate').value,
        items: items,
        notes: document.getElementById('notes').value,
        status: 'draft',
        currency: document.getElementById('currency').value,
        discount: 0
    };

    const isEditMode = document.getElementById('createInvoiceModal').dataset.mode === 'edit';
    const invoiceId = document.getElementById('createInvoiceModal').dataset.invoiceId;
    const modalElement = document.getElementById('createInvoiceModal');

    try {
        // Mark that we're saving to prevent the general close handler from interfering
        modalElement.dataset.saving = 'true';
        const url = isEditMode ? `/api/invoices/update_invoice/${invoiceId}` : '/api/invoices/create_invoice';
        const method = isEditMode ? 'PUT' : 'POST';

        const response = await fetch(url, {
            method: method,
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(invoiceData)
        });

        if (!response.ok) throw new Error(isEditMode ? 'Failed to update invoice' : 'Failed to create invoice');

        const result = await response.json();
        
        // Get the modal instance
        const modal = bootstrap.Modal.getInstance(modalElement);
        
        // Store the currently focused element
        const focusedElement = document.activeElement;
        
        // Add event listener for modal hidden event
        const handleModalHidden = () => {
            // Clear the saving flag
            delete modalElement.dataset.saving;
            // Reset form and mode
            form.reset();
            document.getElementById('customerInfo').style.display = 'none';
            document.getElementById('invoiceDetails').style.display = 'none';
            delete document.getElementById('createInvoiceModal').dataset.mode;
            delete document.getElementById('createInvoiceModal').dataset.invoiceId;
            
            // Reset modal title and button text to create mode
            document.getElementById('createInvoiceModalLabel').textContent = 'Create New Invoice';
            const submitButton = document.querySelector('#createInvoiceModal .btn-primary');
            submitButton.textContent = 'Create Invoice';
            
            // Clear invoice items and add one empty item
            const itemsContainer = document.getElementById('invoiceItems');
            itemsContainer.innerHTML = '';
            addItem();
            
            // Reset customer select
            document.getElementById('customerSelect').value = '';
            
            // Set default dates
            document.getElementById('issueDate').valueAsDate = new Date();
            const dueDate = new Date();
            dueDate.setDate(dueDate.getDate() + 30);
            document.getElementById('dueDate').valueAsDate = dueDate;
            
            // Show success toast after modal is hidden
            showToast(isEditMode ? 'Invoice updated successfully' : 'Invoice created successfully', 'success');
            
            // Refresh invoice list
            loadInvoices();
            
            // Remove the event listener
            modalElement.removeEventListener('hidden.bs.modal', handleModalHidden);
            
            // Return focus to the trigger button or a safe fallback
            if (focusedElement && focusedElement.closest('.modal') !== modalElement) {
                focusedElement.focus();
            } else {
                // Fallback to a safe element if the focused element was inside the modal
                const safeFocusElement = document.querySelector('.btn-primary:not([data-bs-toggle="modal"])');
                if (safeFocusElement) {
                    safeFocusElement.focus();
                }
            }
            
            // Ensure backdrop is removed
            const backdrop = document.querySelector('.modal-backdrop');
            if (backdrop) {
                backdrop.remove();
            }
            
            // Reset modal styles
            modalElement.style.display = 'none';
            modalElement.classList.remove('show');
            document.body.classList.remove('modal-open');
            document.body.style.overflow = '';
            document.body.style.paddingRight = '';
        };
        
        // Add the event listener
        modalElement.addEventListener('hidden.bs.modal', handleModalHidden);
        
        // Hide the modal
        modal.hide();
        
    } catch (error) {
        // Clear the saving flag
        delete modalElement.dataset.saving;
        console.error('Error saving invoice:', error);
        showToast(isEditMode ? 'Failed to update invoice' : 'Failed to create invoice', 'danger');
    }
}

// Helper function to format date for input field
function formatDateForInput(dateString) {
    const date = new Date(dateString);
    return date.toISOString().split('T')[0];
}

// Load invoices
async function loadInvoices() {
    try {
        // Show loading state
        const loadingState = document.getElementById('loading-state');
        const noInvoicesState = document.getElementById('no-invoices-state');
        const invoicesGrid = document.getElementById('invoices-grid');
        
        if (loadingState) loadingState.classList.remove('d-none');
        if (noInvoicesState) noInvoicesState.classList.add('d-none');
        if (invoicesGrid) invoicesGrid.classList.add('d-none');
        
        const response = await fetch('/api/invoices/all_invoices', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        if (!response.ok) throw new Error('Failed to load invoices');
        
        invoices = await response.json();
        updateInvoiceList();
        updateInvoiceCounts();
    } catch (error) {
        console.error('Error loading invoices:', error);
        showToast('Failed to load invoices', 'danger');
        
        // Show error state
        const loadingState = document.getElementById('loading-state');
        const noInvoicesState = document.getElementById('no-invoices-state');
        if (loadingState) loadingState.classList.add('d-none');
        if (noInvoicesState) {
            noInvoicesState.classList.remove('d-none');
            noInvoicesState.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-exclamation-triangle fs-1 text-danger mb-3"></i>
                    <h5>Error loading invoices</h5>
                    <p class="text-muted">Failed to load invoices. Please try refreshing the page.</p>
                    <button type="button" class="btn btn-primary mt-2" onclick="location.reload()">
                        <i class="fas fa-redo me-2"></i> Refresh Page
                    </button>
                </div>
            `;
        }
    }
}

// Update invoice list in the table
function updateInvoiceList(invoicesToShow = null) {
    const loadingState = document.getElementById('loading-state');
    const noInvoicesState = document.getElementById('no-invoices-state');
    const invoicesGrid = document.getElementById('invoices-grid');
    
    // Use provided invoices or fall back to all invoices
    const invoicesToDisplay = invoicesToShow !== null ? invoicesToShow : invoices;
    
    // Hide loading state
    if (loadingState) {
        loadingState.classList.add('d-none');
    }
    
    // Clear existing cards
    if (invoicesGrid) {
        invoicesGrid.innerHTML = '';
    }
    
    if (invoicesToDisplay.length === 0) {
        if (noInvoicesState) {
            noInvoicesState.classList.remove('d-none');
        }
        if (invoicesGrid) {
            invoicesGrid.classList.add('d-none');
        }
        return;
    }
    
    if (noInvoicesState) {
        noInvoicesState.classList.add('d-none');
    }
    
    if (invoicesGrid) {
        invoicesGrid.classList.remove('d-none');
    }
    
    invoicesToDisplay.forEach(invoice => {
        const card = createInvoiceCard(invoice);
        invoicesGrid.appendChild(card);
    });
}

function createInvoiceCard(invoice) {
    const card = document.createElement('div');
    card.className = 'invoice-grid-card';
    card.dataset.invoiceId = invoice.id;
    
    const statusClass = getStatusBadgeClass(invoice.status, invoice.due_date);
    const statusText = getStatusText(invoice.status, invoice.due_date);
    
    card.innerHTML = `
        <div class="invoice-grid-header">
            <div>
                <div class="invoice-grid-number">${invoice.invoice_number}</div>
                <div class="invoice-grid-date">Issued: ${formatDate(invoice.issue_date)}</div>
            </div>
            <span class="invoice-status ${statusClass}">${statusText}</span>
        </div>
        
        <div class="invoice-grid-customer">
            <h6>${invoice.customer.company_name || invoice.customer.name}</h6>
            <p>Due: ${formatDate(invoice.due_date)}</p>
        </div>
        
        <div class="invoice-grid-amount">
            ${formatCurrency(invoice.final_amount, invoice.currency)}
        </div>
        
        <div class="invoice-grid-actions">
            <div class="btn-group">
                <button class="btn btn-sm btn-outline-primary" onclick="viewInvoice(${invoice.id})" title="View Invoice">
                    <i class="fas fa-eye"></i>
                </button>
                <button class="btn btn-sm btn-outline-secondary" onclick="editInvoice(${invoice.id})" title="Edit Invoice">
                    <i class="fas fa-edit"></i>
                </button>
                <button class="btn btn-sm btn-outline-success" onclick="sendInvoice(${invoice.id}, ${invoice.customer_id})" title="Send Invoice">
                    <i class="fas fa-paper-plane"></i>
                </button>
                <button class="btn btn-sm btn-outline-danger" onclick="deleteInvoice(${invoice.id})" title="Delete Invoice">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        </div>
    `;
    
    return card;
}

// Update invoice counts in summary cards
function updateInvoiceCounts() {
    const today = new Date();
    today.setHours(0, 0, 0, 0); // Set to start of day for accurate comparison
    
    const counts = {
        paid: invoices.filter(i => i.status === 'paid').length,
        pending: invoices.filter(i => i.status === 'sent').length,
        overdue: invoices.filter(i => {
            if (i.status !== 'sent') return false;
            if (!i.due_date) return false; // Skip if no due date
            
            try {
                const dueDate = new Date(i.due_date);
                if (isNaN(dueDate.getTime())) return false; // Skip if invalid date
                
                dueDate.setHours(0, 0, 0, 0); // Set to start of day for accurate comparison
                return dueDate < today;
            } catch (error) {
                console.error('Error parsing due date:', i.due_date, error);
                return false;
            }
        }).length
    };
    
    console.log('Invoice counts:', counts);
    console.log('Today:', today);
    console.log('Sample due dates:', invoices.filter(i => i.status === 'sent').map(i => ({
        invoice_number: i.invoice_number,
        due_date: i.due_date,
        parsed_due_date: new Date(i.due_date),
        is_overdue: new Date(i.due_date) < today
    })));
    
    document.getElementById('paid-count').textContent = counts.paid;
    document.getElementById('pending-count').textContent = counts.pending;
    document.getElementById('overdue-count').textContent = counts.overdue;
}

// Handle search
function handleSearch(e) {
    const searchTerm = e.target.value.toLowerCase();
    const filteredInvoices = invoices.filter(invoice => 
        invoice.invoice_number.toLowerCase().includes(searchTerm) ||
        (invoice.customer && (invoice.customer.name || invoice.customer.company_name || '').toLowerCase().includes(searchTerm))
    );
    updateInvoiceList(filteredInvoices);
}

// Handle status filter
function handleStatusFilter(e) {
    const status = e.target.value;
    const filteredInvoices = status === 'all' 
        ? invoices 
        : invoices.filter(invoice => invoice.status === status);
    updateInvoiceList(filteredInvoices);
}

// Handle customer filter
function handleCustomerFilter(e) {
    const customerId = e.target.value;
    const filteredInvoices = customerId === 'all'
        ? invoices
        : invoices.filter(invoice => invoice.customer_id === parseInt(customerId));
    updateInvoiceList(filteredInvoices);
}

// Utility functions
function formatDate(dateString) {
    return new Date(dateString).toLocaleDateString();
}

function formatCurrency(amount, currency) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: currency
    }).format(amount);
}

function getStatusBadgeClass(status, dueDate = null) {
    // Check if invoice is overdue (sent status past due date)
    if (status.toUpperCase() === 'SENT' && dueDate) {
        try {
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            const due = new Date(dueDate);
            
            if (!isNaN(due.getTime())) {
                due.setHours(0, 0, 0, 0);
                
                if (due < today) {
                    return 'warning'; // Orange/yellow for overdue
                }
            }
        } catch (error) {
            console.error('Error parsing due date for badge:', dueDate, error);
        }
    }
    
    switch (status.toUpperCase()) {
        case 'DRAFT':
            return 'secondary';
        case 'SENT':
            return 'info';
        case 'PAID':
            return 'success';
        case 'CANCELLED':
            return 'danger';
        default:
            return 'secondary';
    }
}

function getStatusText(status, dueDate = null) {
    // Check if invoice is overdue (sent status past due date)
    if (status.toUpperCase() === 'SENT' && dueDate) {
        try {
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            const due = new Date(dueDate);
            
            if (!isNaN(due.getTime())) {
                due.setHours(0, 0, 0, 0);
                
                if (due < today) {
                    return 'OVERDUE';
                }
            }
        } catch (error) {
            console.error('Error parsing due date for status text:', dueDate, error);
        }
    }
    
    return status.toUpperCase();
}

function getStatusBadges(status, dueDate = null) {
    const badges = [];
    
    // Check if invoice is overdue (sent status past due date)
    let isOverdue = false;
    if (status.toUpperCase() === 'SENT' && dueDate) {
        try {
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            const due = new Date(dueDate);
            
            if (!isNaN(due.getTime())) {
                due.setHours(0, 0, 0, 0);
                isOverdue = due < today;
            }
        } catch (error) {
            console.error('Error parsing due date for badges:', dueDate, error);
        }
    }
    
    if (isOverdue) {
        // Show both SENT and OVERDUE badges for overdue invoices
        badges.push(`<span class="badge bg-info me-1">SENT</span>`);
        badges.push(`<span class="badge bg-warning">OVERDUE</span>`);
    } else {
        // Show single badge for other statuses
        const badgeClass = getStatusBadgeClass(status, dueDate);
        const statusText = getStatusText(status, dueDate);
        badges.push(`<span class="badge bg-${badgeClass}">${statusText}</span>`);
    }
    
    return badges.join('');
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function showToast(message, type = 'info') {
    const toastContainer = document.querySelector('.toast-container');
    const toast = document.createElement('div');
    
    // Map type to Bootstrap classes with proper contrast
    let bgClass, textClass;
    switch (type) {
        case 'success':
            bgClass = 'bg-success';
            textClass = 'text-white';
            break;
        case 'danger':
        case 'error':
            bgClass = 'bg-danger';
            textClass = 'text-white';
            break;
        case 'warning':
            bgClass = 'bg-warning';
            textClass = 'text-dark';
            break;
        case 'info':
        default:
            bgClass = 'bg-info';
            textClass = 'text-white';
            break;
    }
    
    toast.className = `toast align-items-center ${textClass} ${bgClass} border-0`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    
    const closeButtonClass = textClass === 'text-white' ? 'btn-close-white' : 'btn-close';
    
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                ${message}
            </div>
            <button type="button" class="btn-close ${closeButtonClass} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    
    toastContainer.appendChild(toast);
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
    
    toast.addEventListener('hidden.bs.toast', () => {
        toast.remove();
    });
}

// View Invoice Functions
function viewInvoice(invoiceId) {
    fetch(`/api/invoices/get_invoice/${invoiceId}`, {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${localStorage.getItem('access_token')}`
        }
    })
        .then(response => response.json())
        .then(invoice => {
            console.log(invoice);
            // Populate invoice information
            document.getElementById('view-invoice-number').textContent = invoice.invoice_number;
            document.getElementById('view-invoice-status').innerHTML = getStatusBadges(invoice.status, invoice.due_date);
            document.getElementById('view-issue-date').textContent = formatDate(invoice.issue_date);
            document.getElementById('view-due-date').textContent = formatDate(invoice.due_date);
            document.getElementById('view-currency').textContent = invoice.currency;

            // Populate customer information
            document.getElementById('view-customer-name').textContent = invoice.customer.name;
            document.getElementById('view-company-name').textContent = invoice.customer.company_name || 'N/A';
            document.getElementById('view-customer-email').textContent = invoice.customer.email;
            document.getElementById('view-customer-phone').textContent = invoice.customer.phone || 'N/A';
            document.getElementById('view-tax-id').textContent = invoice.customer.tax_id || 'N/A';
            document.getElementById('view-address').textContent = invoice.customer.address || 'N/A';

            // Populate items
            const itemsList = document.getElementById('view-items-list');
            itemsList.innerHTML = '';
            invoice.items.forEach(item => {
                const row = document.createElement('tr');
                row.innerHTML = `
                    <td>${item.description}</td>
                    <td class="text-end">${item.quantity}</td>
                    <td class="text-end">${formatCurrency(item.unit_price, invoice.currency)}</td>
                    <td class="text-end">${item.tax_rate}%</td>
                    <td class="text-end">${formatCurrency(item.quantity * item.unit_price, invoice.currency)}</td>
                `;
                itemsList.appendChild(row);
            });

            // Populate totals
            document.getElementById('view-subtotal').textContent = formatCurrency(invoice.total_amount, invoice.currency);
            document.getElementById('view-tax').textContent = formatCurrency(invoice.tax_amount, invoice.currency);
            document.getElementById('view-discount').textContent = formatCurrency(invoice.discount || 0, invoice.currency);
            document.getElementById('view-total').textContent = formatCurrency(invoice.final_amount, invoice.currency);

            // Populate notes
            document.getElementById('view-notes').textContent = invoice.notes || 'No notes';

            // Populate attachments
            const attachmentsList = document.getElementById('view-attachments');
            attachmentsList.innerHTML = '';
            if (invoice.attachments && invoice.attachments.length > 0) {
                invoice.attachments.forEach(attachment => {
                    const attachmentItem = document.createElement('a');
                    attachmentItem.href = attachment.url;
                    attachmentItem.className = 'list-group-item list-group-item-action';
                    attachmentItem.innerHTML = `
                        <i class="fas fa-paperclip me-2"></i>${attachment.filename}
                    `;
                    attachmentItem.target = '_blank';
                    attachmentsList.appendChild(attachmentItem);
                });
            } else {
                attachmentsList.innerHTML = '<div class="list-group-item">No attachments</div>';
            }

            // Set up download button
            const downloadBtn = document.getElementById('download-invoice-btn');
            downloadBtn.onclick = async () => {
                try {
                    const response = await fetch(`/api/invoices/${invoiceId}/download`, {
                        method: 'GET',
                        headers: {
                            'Authorization': `Bearer ${localStorage.getItem('access_token')}`
                        }
                    });

                    if (!response.ok) {
                        throw new Error('Failed to download invoice');
                    }

                    // Get the blob from the response
                    const blob = await response.blob();
                    
                    // Create a URL for the blob
                    const url = window.URL.createObjectURL(blob);
                    
                    // Create a temporary link element
                    const link = document.createElement('a');
                    link.href = url;
                    link.download = `invoice_${invoice.invoice_number}.pdf`;
                    
                    // Append to body, click, and remove
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                    
                    // Clean up the URL object
                    window.URL.revokeObjectURL(url);
                } catch (error) {
                    console.error('Error downloading invoice:', error);
                    showToast('Failed to download invoice', 'danger');
                }
            };

            // Set up preview button
            const previewBtn = document.getElementById('previewInvoiceBtn');
            previewBtn.onclick = () => {
                previewInvoice(invoiceId);
            };

            // Show modal
            const viewModal = new bootstrap.Modal(document.getElementById('viewInvoiceModal'));
            viewModal.show();
        })
        .catch(error => {
            console.error('Error loading invoice:', error);
            showToast('Error loading invoice details', 'danger');
        });
}

// Move the previewInvoice function outside the DOMContentLoaded handler
async function previewInvoice(invoiceId) {
    try {
        // Get the access token from localStorage
        const accessToken = localStorage.getItem('access_token');
        if (!accessToken) {
            throw new Error('No access token found');
        }

        // Make the authenticated request to the preview endpoint
        const response = await fetch(`/api/invoices/${invoiceId}/preview`, {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${accessToken}`,
                'Accept': 'text/html'
            }
        });

        if (response.ok) {
            // Get the HTML content from the response
            const htmlContent = await response.text();
            
            // Create a new window
            const previewWindow = window.open('', '_blank');
            
            // Write the HTML content to the new window
            previewWindow.document.write(htmlContent);
            previewWindow.document.close();
        } else {
            throw new Error('Failed to preview invoice');
        }
    } catch (error) {
        console.error('Error previewing invoice:', error);
        showToast('Failed to preview invoice. Please try again.', 'danger');
    }
}

// Helper function to get cookie value
function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
}

// Function to check if chat exists for a customer
async function checkChatExists(customerId) {
    try {
        const response = await fetch(`/api/chats/check/${customerId}`);
        if (response.ok) {
            const data = await response.json();
            return data.exists;
        }
        return false;
    } catch (error) {
        console.error('Error checking chat:', error);
        return false;
    }
}

// Function to send invoice to chat
async function sendToChat(invoiceId, customerId) {
    try {
        const response = await fetch(`/api/invoices/${invoiceId}/send-to-chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ customer_id: customerId })
        });
        
        if (response.ok) {
            showToast('Invoice sent to chat successfully', 'success');
            // Redirect to the chat
            const chatData = await response.json();
            window.location.href = `/chats?chat_id=${chatData.chat_id}`;
        } else {
            const error = await response.json();
            showToast(error.detail, 'danger');
        }
    } catch (error) {
        showToast('Error sending invoice to chat', 'danger');
    }
}

// Initialize chat buttons
async function initializeChatButtons() {
    const sendToChatButtons = document.querySelectorAll('[id^="sendToChatBtn-"]');
    for (const button of sendToChatButtons) {
        const customerId = button.dataset.customerId;
        const chatExists = await checkChatExists(customerId);
        
        if (!chatExists) {
            button.disabled = true;
            button.title = "No chat exists with this customer";
        }
    }
}

// Function to send invoice to customer
async function sendInvoice(invoiceId, customerId) {
    try {
        const response = await fetch(`/api/invoices/send-to-customer`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ invoice_id: invoiceId, customer_id: customerId })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to send invoice');
        }

        const result = await response.json();
        showToast('Invoice sent successfully', 'success');
        
        // Redirect to the chat with the customer
        window.location.href = `/chats?customer_id=${customerId}`;
    } catch (error) {
        console.error('Error sending invoice:', error);
        showToast(error.message, 'danger');
    }
}

// Function to delete an invoice
async function deleteInvoice(invoiceId) {
    if (!confirm('Are you sure you want to delete this invoice? This action cannot be undone.')) {
        return;
    }

    try {
        const response = await fetch(`/api/invoices/delete_invoice/${invoiceId}`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });

        if (!response.ok) {
            throw new Error('Failed to delete invoice');
        }

        showToast('Invoice deleted successfully', 'success');
        loadInvoices(); // Refresh the invoice list
    } catch (error) {
        console.error('Error deleting invoice:', error);
        showToast('Failed to delete invoice', 'danger');
    }
}
