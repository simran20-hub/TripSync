document.addEventListener('DOMContentLoaded', function() {
    const emailInput = document.getElementById('email');
    const emailHelp = document.getElementById('emailHelp');
    const registerForm = document.getElementById('registerForm');

    if (emailInput) {
        emailInput.addEventListener('blur', async function() {
            const email = emailInput.value;
            if (email) {
                try {
                    const response = await fetch(`/verify_email/${email}`);
                    const data = await response.json();
                    
                    if (data.is_valid) {
                        emailHelp.textContent = 'Email is valid!';
                        emailHelp.style.color = 'green';
                    } else {
                        emailHelp.textContent = 'Please enter a valid email address';
                        emailHelp.style.color = 'red';
                    }
                } catch (error) {
                    console.error('Error:', error);
                }
            }
        });
    }

    if (registerForm) {
        registerForm.addEventListener('submit', function(e) {
            if (emailHelp.style.color === 'red') {
                e.preventDefault();
                alert('Please enter a valid email address');
            }
        });
    }
});
