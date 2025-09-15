document.addEventListener('DOMContentLoaded', function() {
    // Prevent multiple initializations
    if (window.companyFormInitialized) {
        return;
    }
    window.companyFormInitialized = true;
    
    // Load company information
    loadCompanyInfo();

    // Handle form submission
    const companyForm = document.getElementById('companyForm');
    if (companyForm) {
        companyForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            // Prevent multiple submissions
            const submitButton = this.querySelector('button[type="submit"]');
            if (submitButton.disabled) {
                return; // Already submitting
            }
            
            saveCompanyInfo();
        });
    }
});

async function loadCompanyInfo() {
    try {
        const response = await fetch('/api/company/info', {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });

        if (response.ok) {
            const data = await response.json();
            // Populate form fields
            document.getElementById('name').value = data.name || '';
            document.getElementById('address').value = data.address || '';
            document.getElementById('phone').value = data.phone || '';
            document.getElementById('email').value = data.email || '';
            document.getElementById('tax_id').value = data.tax_id || '';
            document.getElementById('registration_number').value = data.registration_number || '';
            document.getElementById('bank_name').value = data.bank_name || '';
            document.getElementById('bank_account').value = data.bank_account || '';
            document.getElementById('swift').value = data.swift || '';
        } else if (response.status === 404) {
            // No company info exists yet - form will be empty
            console.log('No company information found');
        } else {
            throw new Error('Failed to load company information');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Error loading company information', 'error');
    }
}

async function saveCompanyInfo() {
    const form = document.getElementById('companyForm');
    const submitButton = form.querySelector('button[type="submit"]');
    const originalButtonText = submitButton.innerHTML;
    
    try {
        // Disable submit button to prevent multiple submissions
        submitButton.disabled = true;
        submitButton.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Saving...';
        
        const formData = new FormData(form);
        const data = Object.fromEntries(formData.entries());
        
        // Remove empty fields
        Object.keys(data).forEach(key => {
            if (!data[key]) delete data[key];
        });

        const method = await checkCompanyExists() ? 'PUT' : 'POST';
        
        const response = await fetch('/api/company', {
            method: method,
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });

        if (response.ok) {
            showToast('Company information saved successfully', 'success');
        } else {
            throw new Error('Failed to save company information');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Error saving company information', 'error');
    } finally {
        // Re-enable submit button
        submitButton.disabled = false;
        submitButton.innerHTML = originalButtonText;
    }
}

async function checkCompanyExists() {
    try {
        const response = await fetch('/api/company/info', {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        return response.ok;
    } catch {
        return false;
    }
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
    
    let icon = 'fa-info-circle';
    if (type === 'success') icon = 'fa-check-circle';
    else if (type === 'warning') icon = 'fa-exclamation-triangle';
    else if (type === 'danger' || type === 'error') icon = 'fa-times-circle';
    
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                <i class="fas ${icon} me-2"></i>
                ${message}
            </div>
            <button type="button" class="btn-close ${closeButtonClass} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    
    toastContainer.appendChild(toast);
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
    
    // Remove toast after it's hidden
    toast.addEventListener('hidden.bs.toast', function() {
        toast.remove();
    });
}
