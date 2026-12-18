from backend.app.core.database import Base, engine

from backend.app.models.analysis import Analysis
from backend.app.models.anomaly import Anomaly


def init_database():

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully!")


if __name__ == "__main__":

    init_database()
