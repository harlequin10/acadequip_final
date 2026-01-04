from backend import models


def test_models_import_and_validate():
    # Simple instantiation to ensure imports and validators run
    u = models.UserCreate(
        email="test@msugensan.edu.ph",
        first_name="Test",
        last_name="User",
        student_id="0000-0000",
        password="pass",
    )
    assert u.email == "test@msugensan.edu.ph"

    upd = models.UserUpdate(first_name="T", student_id="0000-0000")
    assert upd.first_name == "T"
