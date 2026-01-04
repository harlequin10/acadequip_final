document.addEventListener('DOMContentLoaded', function() {
    const API_BASE_URL = 'http://localhost:8000'; // Change if needed
    const token = localStorage.getItem('token'); // Assuming you store JWT token

    // Initialize cart on page load
    loadCart();

    // Remove item functionality
    document.addEventListener('click', async function(e) {
        if (e.target.classList.contains('remove-item') || e.target.closest('.remove-item')) {
            const button = e.target.classList.contains('remove-item') ? e.target : e.target.closest('.remove-item');
            const equipmentId = button.dataset.equipmentId;
            
            if (!equipmentId) {
                alert('Invalid item');
                return;
            }

            try {
                await removeFromCart(equipmentId);
                // Remove item from UI
                const itemElement = button.closest('.cart-item');
                if (itemElement) {
                    itemElement.remove();
                }
                updateOrderSummary();
                alert('Item removed successfully');
            } catch (error) {
                console.error('Error removing item:', error);
                alert('Failed to remove item');
            }
        }
    });

    // Rental duration change
    const durationOptions = document.querySelectorAll('input[name="rental-duration"]');
    durationOptions.forEach(option => {
        option.addEventListener('change', function() {
            updateOrderSummary();
        });
    });

    // Checkout button
    const checkoutBtn = document.querySelector('.checkout-btn');
    if (checkoutBtn) {
        checkoutBtn.addEventListener('click', function() {
            // Get selected duration
            const selectedDuration = document.querySelector('input[name="rental-duration"]:checked').value;
            proceedToCheckout(selectedDuration);
        });
    }

    // Functions
    async function loadCart() {
        try {
            const response = await fetch(`${API_BASE_URL}/cart/`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (!response.ok) {
                throw new Error('Failed to load cart');
            }
            
            const cart = await response.json();
            renderCartItems(cart.items);
            updateOrderSummary();
        } catch (error) {
            console.error('Error loading cart:', error);
        }
    }

    async function removeFromCart(equipmentId) {
        const response = await fetch(`${API_BASE_URL}/cart/remove`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({
                equipment_id: equipmentId,
                quantity: 1 // Remove one item
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to remove item');
        }

        return await response.json();
    }

    function renderCartItems(items) {
        const cartContainer = document.querySelector('.cart-items-container');
        if (!cartContainer) return;

        if (items.length === 0) {
            cartContainer.innerHTML = '<p>Your cart is empty</p>';
            return;
        }

        // Clear existing items
        cartContainer.innerHTML = '';

        items.forEach(async (item) => {
            // Fetch equipment details for each item
            try {
                const eqResponse = await fetch(`${API_BASE_URL}/equipment/${item.equipment_id}`, {
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                
                if (eqResponse.ok) {
                    const equipment = await eqResponse.json();
                    
                    const itemElement = document.createElement('div');
                    itemElement.className = 'cart-item';
                    itemElement.innerHTML = `
                        <div class="item-info">
                            <h4>${equipment.name}</h4>
                            <p>${equipment.category}</p>
                            <p>P${equipment.rate_per_day} per day</p>
                        </div>
                        <div class="item-quantity">
                            <span>Quantity: ${item.quantity}</span>
                        </div>
                        <div class="item-actions">
                            <button class="remove-item" data-equipment-id="${item.equipment_id}">
                                Remove
                            </button>
                        </div>
                    `;
                    cartContainer.appendChild(itemElement);
                }
            } catch (error) {
                console.error('Error loading equipment details:', error);
            }
        });
    }

    async function updateOrderSummary() {
        try {
            // Load cart to get items
            const cartResponse = await fetch(`${API_BASE_URL}/cart/`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (!cartResponse.ok) return;
            
            const cart = await cartResponse.json();
            const selectedDuration = document.querySelector('input[name="rental-duration"]:checked')?.value || 1;
            
            let subtotal = 0;
            
            // Calculate subtotal based on items in cart
            for (const item of cart.items) {
                const eqResponse = await fetch(`${API_BASE_URL}/equipment/${item.equipment_id}`, {
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                
                if (eqResponse.ok) {
                    const equipment = await eqResponse.json();
                    subtotal += equipment.rate_per_day * item.quantity * selectedDuration;
                }
            }
            
            const serviceFee = subtotal * 0.1; // 10% service fee example
            const total = subtotal + serviceFee;
            
            // Update UI
            const subtotalEl = document.querySelector('.subtotal');
            const serviceFeeEl = document.querySelector('.service-fee');
            const durationEl = document.querySelector('.duration');
            const totalEl = document.querySelector('.total');
            
            if (subtotalEl) subtotalEl.textContent = `P${subtotal.toFixed(2)}`;
            if (serviceFeeEl) serviceFeeEl.textContent = `P${serviceFee.toFixed(2)}`;
            if (durationEl) durationEl.textContent = `${selectedDuration} days`;
            if (totalEl) totalEl.textContent = `P${total.toFixed(2)}`;
            
        } catch (error) {
            console.error('Error updating order summary:', error);
        }
    }

    async function proceedToCheckout(duration) {
        try {
            const response = await fetch(`${API_BASE_URL}/orders/create`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    rental_duration: parseInt(duration)
                })
            });
            
            if (response.ok) {
                const result = await response.json();
                alert('Order created successfully!');
                // Clear cart
                await fetch(`${API_BASE_URL}/cart/clear`, {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
                // Redirect to orders page
                window.location.href = '/orders.html';
            } else {
                const error = await response.json();
                alert(`Checkout failed: ${error.detail || 'Unknown error'}`);
            }
        } catch (error) {
            console.error('Error during checkout:', error);
            alert('Checkout failed');
        }
    }
});