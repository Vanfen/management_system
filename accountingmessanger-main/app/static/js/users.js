// Users management JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the users page
    if (window.location.pathname !== '/users') {
        return;
    }
    
    console.log('Users page initialized');
    
    // Elements
    const usersContainer = document.getElementById('users-container');
    const loadingIndicator = document.getElementById('loading-indicator');
    const noUsersMessage = document.getElementById('no-users');
    const userSearch = document.getElementById('user-search');
    const addUserForm = document.getElementById('add-user-form');
    const addUserSubmit = document.getElementById('add-user-submit');
    const userRoleSelect = document.getElementById('user-role-select');
    
    // Initialize
    loadRoles();
    loadUsers();
    setupEventListeners();
    
    // Function to validate password strength (matches server-side validation)
    function validatePasswordStrength(password) {
        // Check minimum length
        if (password.length < 8) {
            return "Password must be at least 8 characters long";
        }
        
        // Check for at least one uppercase letter
        if (!/[A-Z]/.test(password)) {
            return "Password must contain at least one uppercase letter";
        }
        
        // Check for at least one lowercase letter
        if (!/[a-z]/.test(password)) {
            return "Password must contain at least one lowercase letter";
        }
        
        // Check for at least one digit
        if (!/\d/.test(password)) {
            return "Password must contain at least one digit";
        }
        
        // Check for at least one special character
        if (!/[!@#$%^&*()\-_=+\[\]{}|;:'",.<>/?]/.test(password)) {
            return "Password must contain at least one special character";
        }
        
        return null; // Valid password
    }
    
    // Function to load available roles
    async function loadRoles() {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/users/roles/all', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const roles = await response.json();
                populateRoleDropdowns(roles);
            } else {
                console.error('Failed to load roles');
            }
        } catch (error) {
            console.error('Error loading roles:', error);
        }
    }
    
    // Populate role dropdowns with available roles
    function populateRoleDropdowns(roles) {
        // Clear existing options first
        userRoleSelect.innerHTML = '';
        
        // Add options for each role
        roles.forEach(role => {
            const option = document.createElement('option');
            option.value = role;
            option.textContent = role.charAt(0).toUpperCase() + role.slice(1);
            userRoleSelect.appendChild(option);
        });
        
        // Also update any role dropdowns in the edit modal
        const editRoleSelect = document.getElementById('edit-user-role');
        if (editRoleSelect) {
            editRoleSelect.innerHTML = '';
            roles.forEach(role => {
                const option = document.createElement('option');
                option.value = role;
                option.textContent = role.charAt(0).toUpperCase() + role.slice(1);
                editRoleSelect.appendChild(option);
            });
        }
    }
    
    // Function to load all users
    async function loadUsers() {
        try {
            loadingIndicator.classList.remove('d-none');
            noUsersMessage.classList.add('d-none');
            
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/users', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const users = await response.json();
                displayUsers(users);
            } else {
                console.error('Failed to load users');
                loadingIndicator.classList.add('d-none');
                noUsersMessage.classList.remove('d-none');
            }
        } catch (error) {
            console.error('Error loading users:', error);
            loadingIndicator.classList.add('d-none');
            noUsersMessage.classList.remove('d-none');
        }
    }
    
    // Display users in the UI
    function displayUsers(users) {
        loadingIndicator.classList.add('d-none');
        
        // Clear the container
        usersContainer.innerHTML = '';
        
        if (users.length === 0) {
            noUsersMessage.classList.remove('d-none');
            return;
        }
        
        // Create user cards
        users.forEach(user => {
            const userCard = createUserCard(user);
            usersContainer.appendChild(userCard);
        });
    }
    
    // Create a card element for a user
    function createUserCard(user) {
        const col = document.createElement('div');
        col.className = 'col-md-6 col-lg-4 mb-4';
        col.dataset.userId = user.id;
        
        const roleNames = user.roles.map(role => role.name).join(', ');
        const displayName = user.first_name && user.last_name 
            ? `${user.first_name} ${user.last_name}` 
            : user.username;
        
        col.innerHTML = `
            <div class="card h-100">
                <div class="card-body">
                    <div class="d-flex align-items-center mb-3">
                        <div class="avatar me-3 bg-light rounded-circle d-flex align-items-center justify-content-center" style="width: 50px; height: 50px;">
                            <i class="fas fa-user text-primary"></i>
                        </div>
                        <div>
                            <h5 class="card-title mb-0">${displayName}</h5>
                            <span class="badge ${user.is_active ? 'bg-success' : 'bg-secondary'} me-2">
                                ${user.is_active ? 'Active' : 'Inactive'}
                            </span>
                            <span class="badge bg-primary">${roleNames}</span>
                        </div>
                    </div>
                    
                    <div class="card-text mb-3">
                        <p class="mb-1"><i class="fas fa-at me-2 text-muted"></i>${user.username}</p>
                        <p class="mb-1"><i class="fas fa-envelope me-2 text-muted"></i>${user.email}</p>
                        ${user.telegram_nickname ? `<p class="mb-1"><i class="fab fa-telegram me-2 text-muted"></i>${user.telegram_nickname}</p>` : ''}
                    </div>
                    
                    <div class="d-flex justify-content-between align-items-center">
                        <small class="text-muted">Created: ${new Date(user.created_at).toLocaleDateString()}</small>
                        <div class="btn-group">
                            <button class="btn btn-sm btn-outline-primary edit-user-btn" data-user-id="${user.id}">
                                <i class="fas fa-edit"></i>
                            </button>
                            <button class="btn btn-sm btn-outline-danger delete-user-btn" data-user-id="${user.id}">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        return col;
    }
    
    // Set up event listeners
    function setupEventListeners() {
        // Add user form submission
        if (addUserSubmit) {
            addUserSubmit.addEventListener('click', createUser);
        }
        
        // User search
        if (userSearch) {
            userSearch.addEventListener('input', filterUsers);
        }
        
        // Role filter buttons
        const filterButtons = document.querySelectorAll('[data-filter]');
        filterButtons.forEach(button => {
            button.addEventListener('click', function() {
                // Toggle active class
                filterButtons.forEach(btn => btn.classList.remove('active'));
                this.classList.add('active');
                
                // Filter users
                const filterValue = this.dataset.filter;
                filterUsersByRole(filterValue);
            });
        });
        
        // Edit user button (using event delegation)
        usersContainer.addEventListener('click', function(e) {
            if (e.target.closest('.edit-user-btn')) {
                const userId = e.target.closest('.edit-user-btn').dataset.userId;
                openEditUserModal(userId);
            }
            
            if (e.target.closest('.delete-user-btn')) {
                const userId = e.target.closest('.delete-user-btn').dataset.userId;
                confirmDeleteUser(userId);
            }
        });
        
        // Edit user form submission
        const editUserSubmit = document.getElementById('edit-user-submit');
        if (editUserSubmit) {
            editUserSubmit.addEventListener('click', updateUser);
        }
    }
    
    // Filter users by search term
    function filterUsers() {
        const searchTerm = userSearch.value.toLowerCase();
        const userCards = usersContainer.querySelectorAll('.col-md-6');
        
        userCards.forEach(card => {
            const cardText = card.textContent.toLowerCase();
            if (cardText.includes(searchTerm)) {
                card.style.display = 'block';
            } else {
                card.style.display = 'none';
            }
        });
    }
    
    // Filter users by role
    function filterUsersByRole(roleFilter) {
        const userCards = usersContainer.querySelectorAll('.col-md-6');
        
        userCards.forEach(card => {
            const userId = card.dataset.userId;
            const user = card.querySelector('.badge.bg-primary').textContent.toLowerCase();
            
            if (roleFilter === 'all' || user.includes(roleFilter)) {
                card.style.display = 'block';
            } else {
                card.style.display = 'none';
            }
        });
    }
    
    // Create a new user
    async function createUser() {
        try {
            const formData = new FormData(addUserForm);
            
            // Validate password match
            const password = formData.get('password');
            const confirmPassword = formData.get('confirm_password');
            
            if (password !== confirmPassword) {
                alert('Passwords do not match');
                return;
            }
            
            // Validate password strength
            const passwordError = validatePasswordStrength(password);
            if (passwordError) {
                alert(`Password validation failed: ${passwordError}`);
                return;
            }
            
            // Prepare request data
            const userData = {
                username: formData.get('username'),
                email: formData.get('email'),
                password: password,
                first_name: formData.get('first_name'),
                last_name: formData.get('last_name'),
                role_names: [formData.get('role')],
                is_active: formData.get('is_active') === 'on'
            };
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/users', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(userData)
            });
            
            if (response.ok) {
                // Close modal and reload users
                const modalElement = document.getElementById('addUserModal');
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
                addUserForm.reset();
                
                // Reload users
                loadUsers();
            } else {
                const errorData = await response.json();
                alert(`Error creating user: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error creating user:', error);
            alert('Failed to create user. Please try again.');
        }
    }
    
    // Open the edit user modal with user data
    async function openEditUserModal(userId) {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/users/${userId}`, {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const user = await response.json();
                
                // Fill the edit form with user data
                const editForm = document.getElementById('edit-user-form');
                editForm.dataset.userId = user.id;
                
                document.getElementById('edit-user-username').value = user.username;
                document.getElementById('edit-user-email').value = user.email;
                document.getElementById('edit-user-firstname').value = user.first_name || '';
                document.getElementById('edit-user-lastname').value = user.last_name || '';
                document.getElementById('edit-user-active').checked = user.is_active;
                
                // Set role
                const editRoleSelect = document.getElementById('edit-user-role');
                const userRole = user.roles.length > 0 ? user.roles[0].name : 'accountant';
                if (editRoleSelect) {
                    for (let i = 0; i < editRoleSelect.options.length; i++) {
                        if (editRoleSelect.options[i].value === userRole) {
                            editRoleSelect.selectedIndex = i;
                            break;
                        }
                    }
                }
                
                // Show the modal
                const editModal = new bootstrap.Modal(document.getElementById('editUserModal'));
                editModal.show();
            } else {
                console.error('Failed to load user data');
                alert('Failed to load user data');
            }
        } catch (error) {
            console.error('Error loading user data:', error);
            alert('Failed to load user data');
        }
    }
    
    // Update a user
    async function updateUser() {
        try {
            const editForm = document.getElementById('edit-user-form');
            const userId = editForm.dataset.userId;
            
            // Prepare request data
            const userData = {
                username: document.getElementById('edit-user-username').value,
                email: document.getElementById('edit-user-email').value,
                first_name: document.getElementById('edit-user-firstname').value,
                last_name: document.getElementById('edit-user-lastname').value,
                is_active: document.getElementById('edit-user-active').checked,
                role_names: [document.getElementById('edit-user-role').value]
            };
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/users/${userId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(userData)
            });
            
            if (response.ok) {
                // Close modal and reload users
                const modalElement = document.getElementById('editUserModal');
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
                
                // Reload users
                loadUsers();
            } else {
                const errorData = await response.json();
                alert(`Error updating user: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error updating user:', error);
            alert('Failed to update user. Please try again.');
        }
    }
    
    // Confirm user deletion
    function confirmDeleteUser(userId) {
        if (confirm('Are you sure you want to delete this user? This action cannot be undone.')) {
            deleteUser(userId);
        }
    }
    
    // Delete a user
    async function deleteUser(userId) {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch(`/api/users/${userId}`, {
                method: 'DELETE',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                // Remove user card from UI
                const userCard = document.querySelector(`.col-md-6[data-user-id="${userId}"]`);
                if (userCard) {
                    userCard.remove();
                }
                
                // Check if we have any users left
                if (usersContainer.children.length === 0) {
                    noUsersMessage.classList.remove('d-none');
                }
            } else {
                const errorData = await response.json();
                alert(`Error deleting user: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error deleting user:', error);
            alert('Failed to delete user. Please try again.');
        }
    }
}); 