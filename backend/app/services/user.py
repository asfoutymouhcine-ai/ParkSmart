from sqlalchemy.orm import Session  # Session de travail

from app.models import User  # Compte en base
from app.schemas.user import UserUpdate  # Nom déjà validé


def update_user_profile(db: Session, current_user: User, data: UserUpdate) -> User:
    try:
        current_user.nom = data.nom  # Modifie uniquement le nom
        db.commit()  # Valide la transaction
        db.refresh(current_user)  # Relit le profil enregistré
        return current_user  # Renvoie le compte actualisé
    except Exception:  # Échec de la transaction
        db.rollback()  # Annule les opérations en attente
        raise  # Transmet l’erreur à la route
