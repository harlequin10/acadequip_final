// equipment-staff.js - Staff Equipment Management
const API_BASE = 'http://127.0.0.1:8000';

// ========== GLOBAL VARIABLES ==========
let allEquipment = [];
let availableEquipment = [];
let maintenanceEquipment = [];
let brokenEquipment = [];
let updateModal = null;

// ========== INITIALIZATION ==========
function initStaffEquipment() {
    // Check if user is staff
    const userRole = localStorage.getItem('role') || localStorage.getItem('userRole');
    if (userRole !== 'staff' && userRole !== 'manager') {
        alert('❌ Access denied. Only staff can manage equipment inventory.');
        window.location.href = userRole === 'student' ? 'student.html' : 'login.html';
        return;
    }
    
    // Display staff name
    const userName = localStorage.getItem('userName') || 'Staff';
    const profileNameElement = document.getElementById('profileName');
    if (profileNameElement) {
        profileNameElement.textContent = `${userName} (STAFF)`;
    }
    
    // Initialize modal
    const updateModalElement = document.getElementById('updateInventoryModal');
    if (updateModalElement) {
        updateModal = new bootstrap.Modal(updateModalElement);
    }
    
    // Load equipment
    loadEquipment();
    
    // Setup event listeners
    setupEventListeners();
}

// ========== SETUP EVENT LISTENERS ==========
function setupEventListeners() {
    // Search functionality for available equipment
    const searchInput = document.getElementById('searchAvailable');
    if (searchInput) {
        searchInput.addEventListener('input', filterAvailableEquipment);
    }
    
    // Quantity change handlers
    const totalCountInput = document.getElementById('updateTotalCount');
    const maintenanceInput = document.getElementById('updateMaintenanceCount');
    const brokenInput = document.getElementById('updateBrokenCount');
    
    if (totalCountInput) {
        totalCountInput.addEventListener('input', calculateAvailableCount);
    }
    if (maintenanceInput) {
        maintenanceInput.addEventListener('input', calculateAvailableCount);
    }
    if (brokenInput) {
        brokenInput.addEventListener('input', calculateAvailableCount);
    }
}

// ========== LOAD EQUIPMENT ==========
async function loadEquipment() {
    const loadingDiv = document.getElementById('availableLoading');
    if (loadingDiv) loadingDiv.style.display = 'block';
    
    try {
        const token = localStorage.getItem('token');
        if (!token) throw new Error('No authentication token');
        
        const response = await fetch(`${API_BASE}/equipment/`, {
            headers: { 
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (response.ok) {
            const data = await response.json();
            console.log('Loaded equipment data:', data); // Debug log
            allEquipment = data;
            
            // Categorize equipment
            categorizeEquipment();
            
            // Display in separate sections
            displayAvailableEquipment();
            displayMaintenanceEquipment();
            displayBrokenEquipment();
            
            // Update statistics
            updateStatistics();
            
        } else {
            let errorMessage = `Failed to load equipment: ${response.status}`;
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
        console.error('Error loading equipment:', error);
        alert(`Error loading equipment: ${error.message}`);
    } finally {
        if (loadingDiv) loadingDiv.style.display = 'none';
    }
}

// ========== FIXED CATEGORIZE EQUIPMENT FUNCTION ==========
function categorizeEquipment() {
    // Reset arrays
    availableEquipment = [];
    maintenanceEquipment = [];
    brokenEquipment = [];
    
    // Categorize based on actual counts
    allEquipment.forEach(equip => {
        const brokenCount = equip.broken_count || 0;
        const maintenanceCount = equip.maintenance_count || 0;
        const availableCount = equip.available_count || 0;
        const totalCount = equip.total_count || 0;
        
        console.log(`Equipment: ${equip.name}, Broken: ${brokenCount}, Maintenance: ${maintenanceCount}, Status: ${equip.status}`); // Debug
        
        // FIXED: Check if there are broken units OR status is broken
        if (brokenCount > 0 || equip.status === 'broken') {
            brokenEquipment.push(equip);
        }
        
        // FIXED: Check if there are maintenance units OR status is maintenance
        // But don't add if it's already in broken (unless it should show in both)
        if ((maintenanceCount > 0 || equip.status === 'maintenance') && brokenCount === 0) {
            maintenanceEquipment.push(equip);
        }
        
        // FIXED: Check if there are available units AND it's not broken/maintenance
        // OR if status is good/warning
        if ((availableCount > 0 || equip.status === 'good' || equip.status === 'warning') 
            && brokenCount === 0 && maintenanceCount === 0) {
            availableEquipment.push(equip);
        }
    });
    
    console.log('Categorized equipment:', {
        total: allEquipment.length,
        available: availableEquipment.length,
        maintenance: maintenanceEquipment.length,
        broken: brokenEquipment.length
    });
}

// ========== UPDATE STATISTICS ==========
function updateStatistics() {
    const totalEquipment = allEquipment.length;
    const totalAvailableCount = allEquipment.reduce((sum, item) => sum + (item.available_count || 0), 0);
    const totalMaintenanceCount = allEquipment.reduce((sum, item) => sum + (item.maintenance_count || 0), 0);
    const totalBrokenCount = allEquipment.reduce((sum, item) => sum + (item.broken_count || 0), 0);
    
    document.getElementById('totalEquipment').textContent = totalEquipment;
    document.getElementById('availableEquipment').textContent = totalAvailableCount;
    document.getElementById('maintenanceEquipment').textContent = totalMaintenanceCount;
    document.getElementById('brokenEquipment').textContent = totalBrokenCount;
}

// ========== DISPLAY AVAILABLE EQUIPMENT ==========
function displayAvailableEquipment(equipmentArray = availableEquipment) {
    const equipmentDiv = document.getElementById('availableList');
    const emptyDiv = document.getElementById('emptyAvailable');
    
    if (!equipmentDiv) return;
    
    if (equipmentArray.length === 0) {
        equipmentDiv.style.display = 'none';
        if (emptyDiv) emptyDiv.style.display = 'block';
        return;
    }
    
    if (emptyDiv) emptyDiv.style.display = 'none';
    equipmentDiv.style.display = 'block';
    
    let html = `
        <div class="table-responsive">
            <table class="table table-hover">
                <thead class="table-light">
                    <tr>
                        <th>Equipment</th>
                        <th>Category</th>
                        <th>Total</th>
                        <th>Available</th>
                        <th>Maintenance</th>
                        <th>Broken</th>
                        <th>Status</th>
                        <th>Price/Day</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    equipmentArray.forEach(equip => {
        const statusClass = getStatusClass(equip.status);
        const statusText = getStatusText(equip.status);
        const availabilityPercentage = equip.total_count > 0 ? 
            (equip.available_count / equip.total_count) * 100 : 0;
        
        html += `
            <tr>
                <td>
                    <strong>${equip.name || 'Unnamed'}</strong>
                    ${equip.description ? `<br><small class="text-muted">${equip.description.substring(0, 50)}${equip.description.length > 50 ? '...' : ''}</small>` : ''}
                </td>
                <td>${equip.category || 'Uncategorized'}</td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.total_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.available_count || 0}</strong> units
                    </div>
                    <div class="availability-bar">
                        <div class="availability-fill" style="width: ${availabilityPercentage}%"></div>
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.maintenance_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.broken_count || 0}</strong> units
                    </div>
                </td>
                <td><span class="badge ${statusClass}">${statusText}</span></td>
                <td>₱${equip.price_php ? equip.price_php.toFixed(2) : '0.00'}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="openUpdateModal('${equip.id}')">
                        <i class="bi bi-pencil"></i> Edit
                    </button>
                </td>
            </tr>
        `;
    });
    
    html += `
                </tbody>
            </table>
        </div>
    `;
    
    equipmentDiv.innerHTML = html;
}

// ========== DISPLAY MAINTENANCE EQUIPMENT ==========
function displayMaintenanceEquipment() {
    const equipmentDiv = document.getElementById('maintenanceList');
    const emptyDiv = document.getElementById('emptyMaintenance');
    
    if (!equipmentDiv) return;
    
    if (maintenanceEquipment.length === 0) {
        equipmentDiv.style.display = 'none';
        if (emptyDiv) emptyDiv.style.display = 'block';
        return;
    }
    
    if (emptyDiv) emptyDiv.style.display = 'none';
    equipmentDiv.style.display = 'block';
    
    let html = `
        <div class="table-responsive">
            <table class="table table-hover">
                <thead class="table-light">
                    <tr>
                        <th>Equipment</th>
                        <th>Category</th>
                        <th>Total</th>
                        <th>Available</th>
                        <th>In Maintenance</th>
                        <th>Broken</th>
                        <th>Status</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    maintenanceEquipment.forEach(equip => {
        const statusClass = getStatusClass(equip.status);
        const statusText = getStatusText(equip.status);
            
        html += `
            <tr>
                <td>
                    <strong>${equip.name || 'Unnamed'}</strong>
                    ${equip.description ? `<br><small class="text-muted">${equip.description.substring(0, 50)}${equip.description.length > 50 ? '...' : ''}</small>` : ''}
                </td>
                <td>${equip.category || 'Uncategorized'}</td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.total_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.available_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.maintenance_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.broken_count || 0}</strong> units
                    </div>
                </td>
                <td><span class="badge ${statusClass}">${statusText}</span></td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="openUpdateModal('${equip.id}')">
                        <i class="bi bi-pencil"></i> Edit
                    </button>
                </td>
            </tr>
        `;
    });
    
    html += `
                </tbody>
            </table>
        </div>
    `;
    
    equipmentDiv.innerHTML = html;
}

// ========== DISPLAY BROKEN EQUIPMENT ==========
function displayBrokenEquipment() {
    const equipmentDiv = document.getElementById('brokenList');
    const emptyDiv = document.getElementById('emptyBroken');
    
    if (!equipmentDiv) return;
    
    if (brokenEquipment.length === 0) {
        equipmentDiv.style.display = 'none';
        if (emptyDiv) emptyDiv.style.display = 'block';
        return;
    }
    
    if (emptyDiv) emptyDiv.style.display = 'none';
    equipmentDiv.style.display = 'block';
    
    let html = `
        <div class="table-responsive">
            <table class="table table-hover">
                <thead class="table-light">
                    <tr>
                        <th>Equipment</th>
                        <th>Category</th>
                        <th>Total</th>
                        <th>Available</th>
                        <th>Maintenance</th>
                        <th>Broken</th>
                        <th>Status</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    brokenEquipment.forEach(equip => {
        const statusClass = getStatusClass(equip.status);
        const statusText = getStatusText(equip.status);
            
        html += `
            <tr>
                <td>
                    <strong>${equip.name || 'Unnamed'}</strong>
                    ${equip.description ? `<br><small class="text-muted">${equip.description.substring(0, 50)}${equip.description.length > 50 ? '...' : ''}</small>` : ''}
                </td>
                <td>${equip.category || 'Uncategorized'}</td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.total_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.available_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.maintenance_count || 0}</strong> units
                    </div>
                </td>
                <td>
                    <div class="quantity-controls">
                        <strong>${equip.broken_count || 0}</strong> units
                    </div>
                </td>
                <td><span class="badge ${statusClass}">${statusText}</span></td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="openUpdateModal('${equip.id}')">
                        <i class="bi bi-pencil"></i> Edit
                    </button>
                </td>
            </tr>
        `;
    });
    
    html += `
                </tbody>
            </table>
        </div>
    `;
    
    equipmentDiv.innerHTML = html;
}

function getStatusClass(status) {
    switch(status) {
        case 'good': return 'badge-good';
        case 'warning': return 'badge-warning';
        case 'maintenance': return 'badge-maintenance';
        case 'broken': return 'badge-broken';
        default: return 'badge-secondary';
    }
}

function getStatusText(status) {
    switch(status) {
        case 'good': return 'Good';
        case 'warning': return 'Low Stock';
        case 'maintenance': return 'Under Maintenance';
        case 'broken': return 'Broken';
        default: return 'Unknown';
    }
}

// ========== FILTER AVAILABLE EQUIPMENT ==========
function filterAvailableEquipment() {
    const searchInput = document.getElementById('searchAvailable');
    if (!searchInput) return;
    
    const searchTerm = searchInput.value.toLowerCase();
    
    if (!searchTerm) {
        displayAvailableEquipment(availableEquipment);
        return;
    }
    
    const filtered = availableEquipment.filter(equip => {
        const name = (equip.name || '').toLowerCase();
        const category = (equip.category || '').toLowerCase();
        const description = (equip.description || '').toLowerCase();
        
        return name.includes(searchTerm) || 
               category.includes(searchTerm) || 
               description.includes(searchTerm);
    });
    
    displayAvailableEquipment(filtered);
}

// ========== UPDATE INVENTORY MODAL ==========
function openUpdateModal(equipmentId) {
    const equip = allEquipment.find(e => e.id === equipmentId);
    if (!equip) {
        alert('Equipment not found');
        return;
    }
    
    // Set form values
    document.getElementById('updateEquipmentId').value = equipmentId;
    document.getElementById('originalStatus').value = equip.status || 'good';
    document.getElementById('updateEquipmentName').value = equip.name || '';
    document.getElementById('updateTotalCount').value = equip.total_count || 0;
    document.getElementById('updateMaintenanceCount').value = equip.maintenance_count || 0;
    document.getElementById('updateBrokenCount').value = equip.broken_count || 0;
    document.getElementById('updateAvailableCount').value = equip.available_count || 0;
    document.getElementById('updateStatus').value = equip.status || 'good';
    
    // Calculate available count
    calculateAvailableCount();
    
    // Show status help
    document.getElementById('statusHelp').style.display = 'block';
    
    // Clear previous errors
    const updateError = document.getElementById('updateError');
    if (updateError) updateError.classList.add('d-none');
    
    // Show modal
    if (updateModal) updateModal.show();
}

function calculateAvailableCount() {
    const totalCount = parseInt(document.getElementById('updateTotalCount').value) || 0;
    const maintenanceCount = parseInt(document.getElementById('updateMaintenanceCount').value) || 0;
    const brokenCount = parseInt(document.getElementById('updateBrokenCount').value) || 0;
    const availableCountInput = document.getElementById('updateAvailableCount');
    const warningDiv = document.getElementById('quantityWarning');
    const warningText = document.getElementById('quantityWarningText');
    
    // Calculate new available count
    const newAvailable = totalCount - maintenanceCount - brokenCount;
    
    // Update available count (readonly display)
    if (availableCountInput) {
        availableCountInput.value = Math.max(0, newAvailable);
    }
    
    // Show warnings if needed
    if (!warningDiv) return;
    
    let warnings = [];
    
    if (maintenanceCount < 0 || brokenCount < 0) {
        warnings.push('Counts cannot be negative');
    }
    
    if (maintenanceCount + brokenCount > totalCount) {
        warnings.push('Maintenance + Broken units cannot exceed total units');
    }
    
    if (newAvailable < 0) {
        warnings.push('Available units would be negative');
    }
    
    if (warnings.length > 0) {
        warningText.textContent = warnings.join('. ');
        warningDiv.style.display = 'block';
    } else {
        warningDiv.style.display = 'none';
    }
}

async function saveInventoryUpdate() {
    const equipmentId = document.getElementById('updateEquipmentId').value;
    const errorDiv = document.getElementById('updateError');
    
    if (errorDiv) errorDiv.classList.add('d-none');
    
    // Get form values
    const totalCount = parseInt(document.getElementById('updateTotalCount').value);
    const maintenanceCount = parseInt(document.getElementById('updateMaintenanceCount').value) || 0;
    const brokenCount = parseInt(document.getElementById('updateBrokenCount').value) || 0;
    const availableCount = parseInt(document.getElementById('updateAvailableCount').value);
    const newStatus = document.getElementById('updateStatus').value;
    
    // Validate
    if (isNaN(totalCount) || totalCount < 1) {
        if (errorDiv) {
            errorDiv.textContent = 'Total quantity must be at least 1';
            errorDiv.classList.remove('d-none');
        }
        return;
    }
    
    if (maintenanceCount < 0 || brokenCount < 0) {
        if (errorDiv) {
            errorDiv.textContent = 'Counts cannot be negative';
            errorDiv.classList.remove('d-none');
        }
        return;
    }
    
    if (maintenanceCount + brokenCount > totalCount) {
        if (errorDiv) {
            errorDiv.textContent = 'Maintenance + Broken units cannot exceed total units';
            errorDiv.classList.remove('d-none');
        }
        return;
    }
    
    if (availableCount !== totalCount - maintenanceCount - brokenCount) {
        if (errorDiv) {
            errorDiv.textContent = 'Available count calculation is incorrect';
            errorDiv.classList.remove('d-none');
        }
        return;
    }
    
    try {
        const token = localStorage.getItem('token');
        if (!token) {
            throw new Error('Session expired');
        }
        
        // Prepare update data for enhanced backend
        const updateData = {
            total_count: totalCount,
            broken_count: brokenCount,
            maintenance_count: maintenanceCount,
            available_count: availableCount,
            status: newStatus
        };
        
        console.log('Updating equipment inventory:', updateData);
        
        const response = await fetch(`${API_BASE}/equipment/${equipmentId}/inventory`, {
            method: 'PATCH',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(updateData)
        });
        
        if (response.ok) {
            const result = await response.json();
            console.log('Inventory update successful:', result);
            
            // Update local data
            const index = allEquipment.findIndex(e => e.id === equipmentId);
            if (index !== -1) {
                allEquipment[index] = { 
                    ...allEquipment[index], 
                    total_count: totalCount,
                    broken_count: brokenCount,
                    maintenance_count: maintenanceCount,
                    available_count: availableCount,
                    status: newStatus,
                    updated_at: new Date().toISOString()
                };
            }
            
            if (updateModal) updateModal.hide();
            
            // Re-categorize and refresh display
            categorizeEquipment();
            displayAvailableEquipment();
            displayMaintenanceEquipment();
            displayBrokenEquipment();
            updateStatistics();
            
            alert('✅ Equipment inventory updated successfully!');
            
        } else {
            let errorMessage = 'Update failed';
            try {
                const errorData = await response.json();
                console.log('Error response:', errorData);
                
                if (errorData.detail) {
                    errorMessage = errorData.detail;
                } else if (errorData.message) {
                    errorMessage = errorData.message;
                }
            } catch (e) {
                errorMessage = `Error ${response.status}: ${response.statusText}`;
            }
            
            throw new Error(errorMessage);
        }
        
    } catch (error) {
        console.error('Error updating inventory:', error);
        
        // Show error in modal
        if (errorDiv) {
            errorDiv.textContent = `❌ ${error.message}`;
            errorDiv.classList.remove('d-none');
        }
        
        alert(`❌ Failed to update inventory: ${error.message}`);
    }
}

// ========== LOGOUT FUNCTION ==========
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
window.initStaffEquipment = initStaffEquipment;
window.openUpdateModal = openUpdateModal;
window.saveInventoryUpdate = saveInventoryUpdate;
window.logout = logout;
window.filterAvailableEquipment = filterAvailableEquipment;
window.calculateAvailableCount = calculateAvailableCount;

// Auto-initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', initStaffEquipment);