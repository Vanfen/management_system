// Profile page JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the profile page
    if (window.location.pathname !== '/profile') {
        return;
    }

    console.log('Profile page initialized');

    // Get form elements
    const profileForm = document.getElementById('profile-form');
    const saveProfileBtn = document.getElementById('save-profile-btn');
    const passwordForm = document.getElementById('password-form');
    const changePasswordBtn = document.getElementById('change-password-btn');
    const profileAlert = document.getElementById('profile-alert');
    const passwordAlert = document.getElementById('password-alert');

    // Initialize
    loadUserProfile();
    setupEventListeners();

    // Function to load user profile data
    function loadUserProfile() {
        // Try to get user data from localStorage
        const userData = localStorage.getItem('user_data');
        
        if (userData) {
            try {
                const user = JSON.parse(userData);
                populateProfileForm(user);
            } catch (error) {
                console.error('Error parsing user data:', error);
                // If parsing fails, try to fetch it
                fetchUserProfile();
            }
        } else {
            // If no cached data, fetch from API
            fetchUserProfile();
        }
    }

    // Fetch user profile from API
    async function fetchUserProfile() {
        try {
            const accessToken = localStorage.getItem('access_token');
            
            if (!accessToken) {
                showAlert(profileAlert, 'danger', 'Not authenticated. Please log in again.');
                return;
            }
            
            const response = await fetch('/api/users/me', {
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                }
            });
            
            if (response.ok) {
                const userData = await response.json();
                // Cache the user data
                localStorage.setItem('user_data', JSON.stringify(userData));
                // Populate form
                populateProfileForm(userData);
            } else {
                showAlert(profileAlert, 'danger', 'Failed to load profile data.');
            }
        } catch (error) {
            console.error('Error fetching user profile:', error);
            showAlert(profileAlert, 'danger', 'Error loading profile data.');
        }
    }

    // Populate form with user data
    function populateProfileForm(user) {
        if (!profileForm) return;

        // Basic info
        document.getElementById('profile-username').value = user.username || '';
        document.getElementById('profile-email').value = user.email || '';
        
        // Additional info
        if (document.getElementById('profile-first-name')) {
            document.getElementById('profile-first-name').value = user.first_name || '';
        }
        if (document.getElementById('profile-last-name')) {
            document.getElementById('profile-last-name').value = user.last_name || '';
        }
        if (document.getElementById('profile-telegram')) {
            document.getElementById('profile-telegram').value = user.telegram_nickname || '';
        }
        
        // Populate role field
        const roleElem = document.getElementById('profile-user-role');
        if (roleElem && user.roles && user.roles.length > 0) {
            const roleNames = user.roles.map(role => 
                role.name.charAt(0).toUpperCase() + role.name.slice(1)
            ).join(', ');
            console.log("Role names:", roleNames);
            console.log("Role element:", roleElem);
            
            // Try different ways to set the value
            try {
                roleElem.value = roleNames;
                // If that didn't work, try setting innerText
                if (!roleElem.value) {
                    roleElem.innerText = roleNames;
                }
            } catch (e) {
                console.error("Error setting role value:", e);
            }
        }
    }

    // Set up event listeners
    function setupEventListeners() {
        // Profile form submission
        if (saveProfileBtn) {
            saveProfileBtn.addEventListener('click', updateProfile);
        }
        
        // Password form submission
        if (changePasswordBtn) {
            changePasswordBtn.addEventListener('click', changePassword);
        }
    }

    // Update user profile
    async function updateProfile() {
        try {
            if (!profileForm) return;
            
            // Get form data
            const formData = new FormData(profileForm);
            
            // Prepare request data
            const profileData = {
                username: formData.get('username'),
                email: formData.get('email'),
                first_name: formData.get('first_name') || null,
                last_name: formData.get('last_name') || null,
                telegram_nickname: formData.get('telegram_nickname') || null
            };
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/users/me', {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(profileData)
            });
            
            if (response.ok) {
                const updatedData = await response.json();
                // Update localStorage
                localStorage.setItem('user_data', JSON.stringify(updatedData));
                
                // Show success message
                showAlert(profileAlert, 'success', 'Profile updated successfully!');
                
                // Update displayed profile data in the sidebar and navbar
                updateUIWithNewProfileData(updatedData);
            } else {
                const errorData = await response.json();
                showAlert(profileAlert, 'danger', `Error updating profile: ${errorData.detail}`);
            }
        } catch (error) {
            console.error('Error updating profile:', error);
            showAlert(profileAlert, 'danger', 'Failed to update profile. Please try again.');
        }
    }

    // Change password
    async function changePassword() {
        try {
            if (!passwordForm) return;
            
            // Get form data
            const formData = new FormData(passwordForm);
            
            // Check if passwords match
            const newPassword = formData.get('new_password');
            const confirmPassword = formData.get('confirm_password');
            
            if (newPassword !== confirmPassword) {
                showAlert(passwordAlert, 'danger', 'New passwords do not match.');
                return;
            }
            
            // Prepare request data
            const passwordData = {
                current_password: formData.get('current_password'),
                new_password: newPassword
            };
            
            // Send request
            const accessToken = localStorage.getItem('access_token');
            
            const response = await fetch('/api/users/me/password', {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${accessToken}`
                },
                body: JSON.stringify(passwordData)
            });
            
            if (response.ok) {
                // Show success message
                showAlert(passwordAlert, 'success', 'Password changed successfully!');
                
                // Reset form
                passwordForm.reset();
            } else {
                let errorMessage = 'Failed to change password.';
                try {
                    const errorData = await response.json();
                    console.log("Error data:", errorData);
                    
                    if (errorData.detail && Array.isArray(errorData.detail) && errorData.detail.length > 0) {
                        // Handle Pydantic validation errors
                        const firstError = errorData.detail[0];
                        errorMessage = firstError.msg || "Validation error";
                    } else if (typeof errorData.detail === 'string') {
                        // Handle simple string errors
                        errorMessage = errorData.detail;
                    } else {
                        // Fallback to stringifying the entire response
                        errorMessage = "Server error: " + JSON.stringify(errorData);
                    }
                } catch (parseError) {
                    console.error('Error parsing error response:', parseError);
                    errorMessage = `Server error: ${response.status} ${response.statusText}`;
                }
                showAlert(passwordAlert, 'danger', errorMessage);
            }
        } catch (error) {
            console.error('Error changing password:', error);
            showAlert(passwordAlert, 'danger', `Failed to change password: ${error.message}`);
        }
    }

    // Update UI elements with new profile data
    function updateUIWithNewProfileData(user) {
        // Update sidebar user info
        const sidebarName = document.getElementById('user-name');
        if (sidebarName) {
            sidebarName.textContent = user.username;
        }
        
        // Update navbar user info
        const navbarName = document.getElementById('navbar-username');
        if (navbarName) {
            navbarName.textContent = user.first_name + ' ' + user.last_name;
        }
    }

    // Helper function to show alerts
    function showAlert(alertElement, type, message) {
        if (!alertElement) return;
        
        // Set alert type and message
        alertElement.className = `alert alert-${type} mt-3`;
        alertElement.textContent = message;
        alertElement.style.display = 'block';
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            alertElement.style.display = 'none';
        }, 5000);
    }
}); 