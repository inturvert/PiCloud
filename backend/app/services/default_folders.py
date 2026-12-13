
from app.database.connection import SessionLocal
from app.database.models import User, Folder


DEV_USER_ID = 1

DEFAULT_FOLDERS = {
    "documents": "Documents",
    "pictures": "Pictures",
    "music": "Music",
    "videos": "Videos",
}


def initialize_default_folders():
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == DEV_USER_ID
        ).first()

        if not user:
            raise RuntimeError(
                "Development user not found. "
                "Cannot initialize default folders."
            )

        created = []
        existing = []

        for system_key, folder_name in DEFAULT_FOLDERS.items():

            # Check whether this system folder already exists.
            folder = db.query(Folder).filter(
                Folder.owner_id == DEV_USER_ID,
                Folder.system_key == system_key,
            ).first()

            if folder:
                # Repair its name/location if necessary.
                if folder.parent_id is not None:
                    raise RuntimeError(
                        f"Default folder '{folder_name}' "
                        "is not located at the root."
                    )

                if folder.name != folder_name:
                    folder.name = folder_name

                existing.append(folder_name)
                continue

            # Reuse an existing root folder with the same name.
            folder = db.query(Folder).filter(
                Folder.owner_id == DEV_USER_ID,
                Folder.parent_id.is_(None),
                Folder.name == folder_name,
                Folder.system_key.is_(None),
            ).first()

            if folder:
                folder.system_key = system_key
                existing.append(folder_name)
                continue

            # Otherwise create the default folder.
            folder = Folder(
                name=folder_name,
                parent_id=None,
                owner_id=DEV_USER_ID,
                system_key=system_key,
            )

            db.add(folder)
            created.append(folder_name)

        db.commit()

        return {
            "created": created,
            "existing": existing,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    result = initialize_default_folders()

    print("Default folder initialization completed.")
    print("Created:", result["created"])
    print("Already present:", result["existing"])
