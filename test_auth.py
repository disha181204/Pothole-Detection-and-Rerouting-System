
from auth import register_user, login_user

# Test registration
success, message = register_user(
    "Test User",
    "testuser@example.com",
    "Test@12345"
)

print("Registration:", message)

# Test login
user = login_user("testuser@example.com", "Test@12345")

if user:
    print("Login successful!")
    print("User details:", user)
else:
    print("Login failed!")
