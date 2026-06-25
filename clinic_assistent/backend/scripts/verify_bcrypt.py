from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_bcrypt():
    try:
        password = "testpassword123"
        hashed = pwd_context.hash(password)
        print(f"Hashing successful!")
        print(f"Hash: {hashed}")
        is_correct = pwd_context.verify(password, hashed)
        print(f"Verification successful: {is_correct}")
    except Exception as e:
        print(f"Verification FAILED with error: {e}")

if __name__ == "__main__":
    verify_bcrypt()
