// staffprofile.js - Staff Management JavaScript
const STAFF_API_BASE = 'http://127.0.0.1:8000';

// ========== GLOBAL VARIABLES ==========
let allStaff = [];
let editModal = null;

// ========== INITIALIZATION ==========
function initStaffProfile() {
    // Check if user is a manager
    const userRole = localStorage.getItem('role');
    if (userRole !== 'manager') {
        alert('❌ Access denied. Only managers can access staff management.');
        window.location.href = 'login.html';
        return;
    }
    
    // Display manager name
    const userName = localStorage.getItem('userName') || 'Manager';
    const profileNameElement = document.getElementById('profileName');
    if (profileNameElement) {
        profileNameElement.textContent = `${userName} (MANAGER)`;
    }
    
    // Initialize modals if they exist
    const editModalElement = document.getElementById('editStaffModal');
    
    if (editModalElement) {
        editModal = new bootstrap.Modal(editModalElement);
    }
    
    // Load staff list
    loadStaffList();
    
    // Initialize form if it exists
    const addStaffForm = document.getElementById('addStaffForm');
    if (addStaffForm) {
        initStaffForm();
    }
    
    // Setup search if it exists
    const searchInput = document.getElementById('searchStaff');
    if (searchInput) {
        searchInput.addEventListener('input', filterStaffList);
    }
    
    // Setup toggle button if it exists
    const toggleBtn = document.getElementById('toggleAddStaffBtn');
    if (toggleBtn) {
        toggleBtn.addEventListener('click', toggleAddStaffSection);
    }
}

// ========== TOGGLE ADD STAFF SECTION ==========
function toggleAddStaffSection() {
    const addSection = document.getElementById('addStaffSection');
    if (!addSection) return;
    
    if (addSection.style.display === 'none' || addSection.style.display === '') {
        addSection.style.display = 'block';
        // Scroll to form
        addSection.scrollIntoView({ behavior: 'smooth' });
        // Reset form
        const addStaffForm = document.getElementById('addStaffForm');
        if (addStaffForm) {
            addStaffForm.reset();
        }
        hideMessages();
    } else {
        addSection.style.display = 'none';
    }
}

function hideMessages() {
    const errorDiv = document.getElementById('errorMessage');
    const successDiv = document.getElementById('successMessage');
    
    if (errorDiv) errorDiv.classList.add('d-none');
    if (successDiv) successDiv.classList.add('d-none');
}

// ========== STAFF LIST FUNCTIONS ==========
async function loadStaffList() {
    const loadingDiv = document.getElementById('staffLoading');
    const staffDiv = document.getElementById('staffList');
    const emptyDiv = document.getElementById('emptyStaff');
    
    if (!loadingDiv || !staffDiv) return;
    
    loadingDiv.style.display = 'block';
    staffDiv.style.display = 'none';
    if (emptyDiv) emptyDiv.style.display = 'none';
    
    try {
        const token = localStorage.getItem('token');
        if (!token) throw new Error('No authentication token');
        
        console.log('Loading staff from /users/ endpoint...');
        const response = await fetch(`${STAFF_API_BASE}/users/`, {
            headers: { 
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });
        
        console.log('Response status:', response.status);
        
        if (response.ok) {
            const data = await response.json();
            console.log('Users data received:', data);
            
            // Filter to show only staff and managers (not students)
            allStaff = data.filter(user => 
                user.role === 'staff' || user.role === 'manager'
            );
            
            console.log('Filtered staff:', allStaff);
            
            displayStaffList(allStaff);
            
            if (allStaff.length === 0) {
                if (emptyDiv) {
                    emptyDiv.style.display = 'block';
                    staffDiv.style.display = 'none';
                }
            } else {
                if (emptyDiv) emptyDiv.style.display = 'none';
                staffDiv.style.display = 'block';
            }
            
        } else {
            let errorMessage = `Failed to load users: ${response.status}`;
            try {
                const errorData = await response.json();
                if (errorData.detail) {
                    errorMessage = errorData.detail;
                }
            } catch (e) {
                // Ignore JSON parse error
            }
            
            throw new Error(errorMessage);
        }
        
    } catch (error) {
        console.error('Error loading staff:', error);
        
        if (emptyDiv) {
            emptyDiv.style.display = 'block';
            emptyDiv.innerHTML = `
                <div class="text-center py-4">
                    <i class="bi bi-exclamation-triangle text-warning" style="font-size: 48px;"></i>
                    <h4 class="text-muted mt-3">Error Loading Staff</h4>
                    <p class="text-muted">${error.message}</p>
                </div>
            `;
        }
        
    } finally {
        loadingDiv.style.display = 'none';
    }
}

function displayStaffList(staffArray) {
    const staffDiv = document.getElementById('staffList');
    if (!staffDiv) return;
    
    if (staffArray.length === 0) {
        staffDiv.innerHTML = '<p class="text-center py-4">No staff members found.</p>';
        return;
    }
    
    let html = `
        <div class="table-responsive">
            <table class="table table-hover">
                <thead class="table-light">
                    <tr>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Role</th>
                        <th>Status</th>
                        <th>Created</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    staffArray.forEach(staff => {
        const statusClass = staff.is_active ? 'badge bg-success' : 'badge bg-danger';
        const statusText = staff.is_active ? 'Active' : 'Inactive';
        const roleClass = staff.role === 'manager' ? 'badge bg-warning' : 'badge bg-info';
        const roleText = staff.role === 'manager' ? 'MANAGER' : 'STAFF';
        
        const createdDate = staff.created_at ? 
            new Date(staff.created_at).toLocaleDateString() : 'N/A';
        
        html += `
            <tr>
                <td>
                    <strong>${staff.first_name || ''} ${staff.last_name || ''}</strong>
                </td>
                <td>${staff.email || ''}</td>
                <td><span class="${roleClass}">${roleText}</span></td>
                <td><span class="${statusClass}">${statusText}</span></td>
                <td>${createdDate}</td>
                <td>
                    <div class="btn-group btn-group-sm">
                        <button class="btn btn-outline-primary" onclick="editStaff('${staff.id}')">
                            <i class="bi bi-pencil"></i> Edit
                        </button>
                        <button class="btn btn-outline-danger" onclick="confirmDelete('${staff.id}')">
                            <i class="bi bi-trash"></i> Delete
                        </button>
                    </div>
                </td>
            </tr>
        `;
    });
    
    html += `
                </tbody>
            </table>
        </div>
    `;
    
    staffDiv.innerHTML = html;
}

function filterStaffList() {
    const searchInput = document.getElementById('searchStaff');
    if (!searchInput) return;
    
    const searchTerm = searchInput.value.toLowerCase();
    
    if (!searchTerm) {
        displayStaffList(allStaff);
        return;
    }
    
    const filtered = allStaff.filter(staff => {
        const fullName = `${staff.first_name || ''} ${staff.last_name || ''}`.toLowerCase();
        const email = (staff.email || '').toLowerCase();
        const role = (staff.role || '').toLowerCase();
        
        return fullName.includes(searchTerm) || 
               email.includes(searchTerm) || 
               role.includes(searchTerm);
    });
    
    displayStaffList(filtered);
}

// ========== STAFF FORM FUNCTIONS ==========
function initStaffForm() {
    const form = document.getElementById('addStaffForm');
    if (!form) return;
    
    const confirmPassword = document.getElementById('confirmPassword');
    const password = document.getElementById('password');
    
    // Password match validation
    if (confirmPassword && password) {
        confirmPassword.addEventListener('input', function() {
            if (password.value !== this.value) {
                this.classList.add('is-invalid');
            } else {
                this.classList.remove('is-invalid');
            }
        });
        
        password.addEventListener('input', function() {
            if (confirmPassword.value && password.value !== confirmPassword.value) {
                confirmPassword.classList.add('is-invalid');
            } else {
                confirmPassword.classList.remove('is-invalid');
            }
        });
    }
    
    // Form submission
    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        await createStaffAccount();
    });
}

async function createStaffAccount() {
    const submitBtn = document.getElementById('submitBtn');
    const errorDiv = document.getElementById('errorMessage');
    const successDiv = document.getElementById('successMessage');
    
    if (!submitBtn) return;
    
    // Reset messages
    if (errorDiv) errorDiv.classList.add('d-none');
    if (successDiv) successDiv.classList.add('d-none');
    
    // Validate form
    if (!validateStaffForm()) {
        return;
    }
    
    // Prepare staff data according to your backend UserCreate model
    const staffData = {
        email: document.getElementById('email').value.trim(),
        first_name: document.getElementById('firstName').value.trim(),
        last_name: document.getElementById('lastName').value.trim(),
        password: document.getElementById('password').value,
        role: document.getElementById('role').value, // 'staff' or 'manager'
        student_id: null // Staff doesn't need student_id
    };
    
    // Add department if you have the field
    const department = document.getElementById('department');
    if (department && department.value.trim()) {
        // Note: Your backend may not have department field
        // You might need to modify your backend to include it
    }
    
    try {
        // Update UI
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Creating...';
        
        // Get manager token
        const token = localStorage.getItem('token');
        if (!token) {
            throw new Error('Manager session expired. Please login again.');
        }
        
        console.log('Creating staff with data:', staffData);
        
        // Use the correct endpoint: /users/create_user
        const response = await fetch(`${STAFF_API_BASE}/users/create_user`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify(staffData)
        });
        
        console.log('Response status:', response.status);
        
        if (response.ok) {
            const result = await response.json();
            console.log('Staff created successfully:', result);
            
            if (successDiv) {
                successDiv.innerHTML = `
                    ✅ <strong>Staff account created successfully!</strong><br>
                    Name: ${result.first_name} ${result.last_name}<br>
                    Email: ${result.email}<br>
                    Role: ${result.role}<br>
                    <small>They can now login with the provided credentials.</small>
                `;
                successDiv.classList.remove('d-none');
            }
            
            // Clear form
            const form = document.getElementById('addStaffForm');
            if (form) form.reset();
            
            // Reload staff list
            setTimeout(() => {
                loadStaffList();
                
                // Hide add section
                const addSection = document.getElementById('addStaffSection');
                if (addSection) {
                    addSection.style.display = 'none';
                }
                
                // Hide success message after delay
                if (successDiv) {
                    setTimeout(() => {
                        successDiv.classList.add('d-none');
                    }, 5000);
                }
            }, 1500);
            
        } else {
            let errorMessage = 'Failed to create staff';
            try {
                const errorData = await response.json();
                console.log('Error from server:', errorData);
                
                if (errorData.detail) {
                    errorMessage = errorData.detail;
                }
            } catch (e) {
                errorMessage = `Error ${response.status}: ${response.statusText}`;
            }
            
            throw new Error(errorMessage);
        }
        
    } catch (error) {
        console.error('Staff creation error:', error);
        
        // Show error
        if (errorDiv) {
            errorDiv.textContent = `❌ ${error.message}`;
            errorDiv.classList.remove('d-none');
            errorDiv.scrollIntoView({ behavior: 'smooth' });
        }
    } finally {
        // Reset button
        submitBtn.disabled = false;
        submitBtn.textContent = 'Create Staff Account';
    }
}

function validateStaffForm() {
    const form = document.getElementById('addStaffForm');
    if (!form) return false;
    
    const inputs = form.querySelectorAll('input[required], select[required]');
    let isValid = true;
    
    // Clear previous validation
    inputs.forEach(input => {
        input.classList.remove('is-invalid');
    });
    
    // Check required fields
    inputs.forEach(input => {
        if (!input.value.trim()) {
            input.classList.add('is-invalid');
            isValid = false;
        }
    });
    
    // Validate email
    const email = document.getElementById('email');
    if (email) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (email.value && !emailRegex.test(email.value)) {
            email.classList.add('is-invalid');
            isValid = false;
        }
    }
    
    // Check password match
    const password = document.getElementById('password');
    const confirmPassword = document.getElementById('confirmPassword');
    if (password && confirmPassword && password.value !== confirmPassword.value) {
        confirmPassword.classList.add('is-invalid');
        isValid = false;
    }
    
    // Check password length
    if (password && password.value.length < 6) {
        password.classList.add('is-invalid');
        isValid = false;
    }
    
    return isValid;
}

// ========== EDIT STAFF FUNCTIONS ==========
function editStaff(staffId) {
    const staff = allStaff.find(s => s.id == staffId || s._id == staffId);
    if (!staff) {
        alert('Staff member not found');
        return;
    }
    
    // Set form values
    const editStaffId = document.getElementById('editStaffId');
    const editFirstName = document.getElementById('editFirstName');
    const editLastName = document.getElementById('editLastName');
    const editEmail = document.getElementById('editEmail');
    const editRole = document.getElementById('editRole');
    const editStatus = document.getElementById('editStatus');
    
    if (editStaffId) editStaffId.value = staffId;
    if (editFirstName) editFirstName.value = staff.first_name || '';
    if (editLastName) editLastName.value = staff.last_name || '';
    if (editEmail) editEmail.value = staff.email || '';
    if (editRole) editRole.value = staff.role || 'staff';
    if (editStatus) editStatus.value = staff.is_active ? 'active' : 'inactive';
    
    // Clear previous errors
    const editError = document.getElementById('editError');
    if (editError) editError.classList.add('d-none');
    
    // Show modal
    if (editModal) editModal.show();
}

async function saveStaffChanges() {
    const staffId = document.getElementById('editStaffId').value;
    const errorDiv = document.getElementById('editError');
    
    if (errorDiv) errorDiv.classList.add('d-none');
    
    // Get form values
    const firstName = document.getElementById('editFirstName').value.trim();
    const lastName = document.getElementById('editLastName').value.trim();
    const email = document.getElementById('editEmail').value.trim();
    const role = document.getElementById('editRole').value;
    const is_active = document.getElementById('editStatus').value === 'active';
    
    try {
        const token = localStorage.getItem('token');
        if (!token) {
            throw new Error('Session expired');
        }
        
        console.log('Trying to update staff ID:', staffId);
        console.log('New role:', role);
        
        // Prepare update data
        const updateData = {
            first_name: firstName,
            last_name: lastName,
            email: email,
            role: role,
            is_active: is_active
        };
        
        console.log('Update data:', updateData);
        
        // METHOD 1: Try your backend endpoint PATCH /users/{user_id}
        const response = await fetch(`${STAFF_API_BASE}/users/${staffId}`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify(updateData)
        });
        
        console.log('Response status:', response.status);
        
        if (response.ok) {
            const result = await response.json();
            console.log('Update successful:', result);
            
            // Update local data
            const index = allStaff.findIndex(s => s.id == staffId || s._id == staffId);
            if (index !== -1) {
                allStaff[index] = { 
                    ...allStaff[index], 
                    first_name: firstName,
                    last_name: lastName,
                    email: email,
                    role: role,
                    is_active: is_active
                };
            }
            
            if (editModal) editModal.hide();
            displayStaffList(allStaff);
            alert('✅ Staff updated successfully!');
            
        } else {
            // Try to get error message
            let errorMessage = 'Update failed';
            try {
                const errorData = await response.json();
                console.log('Error response:', errorData);
                
                if (errorData.detail) {
                    errorMessage = errorData.detail;
                } else if (Array.isArray(errorData.detail)) {
                    errorMessage = errorData.detail.map(err => err.msg || err).join(', ');
                }
            } catch (e) {
                errorMessage = `Error ${response.status}: ${response.statusText}`;
            }
            
            throw new Error(errorMessage);
        }
        
    } catch (error) {
        console.error('Error updating staff:', error);
        
        // Show error in modal
        if (errorDiv) {
            errorDiv.innerHTML = `
                <strong>❌ Update failed:</strong> ${error.message}<br>
                <small>Check browser console for details.</small>
            `;
            errorDiv.classList.remove('d-none');
        }
        
        // Also show alert for user
        alert(`❌ Failed to update: ${error.message}`);
    }
}

// ========== DELETE STAFF FUNCTIONS ==========
function confirmDelete(staffId) {
    const staff = allStaff.find(s => s.id == staffId || s._id == staffId);
    if (!staff) {
        alert('Staff member not found');
        return;
    }
    
    // Show confirmation
    if (confirm(`Are you sure you want to delete ${staff.first_name} ${staff.last_name}?`)) {
        deleteStaff(staffId);
    }
}

async function deleteStaff(staffId) {
    try {
        const token = localStorage.getItem('token');
        if (!token) {
            throw new Error('Session expired');
        }
        
        // Call your backend endpoint - Use DELETE /users/{user_id}
        const response = await fetch(`${STAFF_API_BASE}/users/${staffId}`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${token}`
            }
        });
        
        console.log('Delete response status:', response.status);
        
        if (response.ok) {
            // Remove from local data
            const index = allStaff.findIndex(s => s.id == staffId || s._id == staffId);
            if (index !== -1) {
                allStaff.splice(index, 1);
            }
            
            // Refresh display
            displayStaffList(allStaff);
            alert('✅ Staff deleted successfully!');
            
        } else {
            let errorMessage = 'Failed to delete staff';
            try {
                const errorData = await response.json();
                if (errorData.detail) {
                    errorMessage = errorData.detail;
                }
            } catch (e) {
                errorMessage = `Error ${response.status}: ${response.statusText}`;
            }
            
            throw new Error(errorMessage);
        }
        
    } catch (error) {
        console.error('Error deleting staff:', error);
        alert(`❌ Failed to delete staff: ${error.message}`);
    }
}

// ========== UTILITY FUNCTIONS ==========
function logout() {
    if (confirm('Are you sure you want to logout?')) {
        localStorage.removeItem('token');
        localStorage.removeItem('userName');
        localStorage.removeItem('role');
        localStorage.removeItem('userId');
        window.location.href = 'login.html';
    }
}

// ========== EXPORT FUNCTIONS FOR GLOBAL USE ==========
// Make functions available globally
window.initStaffProfile = initStaffProfile;
window.toggleAddStaffSection = toggleAddStaffSection;
window.editStaff = editStaff;
window.saveStaffChanges = saveStaffChanges;
window.confirmDelete = confirmDelete;
window.deleteStaff = deleteStaff;
window.logout = logout;
window.filterStaffList = filterStaffList;

// Auto-initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', initStaffProfile);