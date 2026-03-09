import os
import sys

# 프로젝트 루트 경로를 sys.path에 추가하여 모듈 임포트 버그 방지
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.exc import OperationalError

from config import DATABASE_URL
from database.models import Base

# SQLAlchemy Engine
try:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True, 
        pool_recycle=3600,
        echo=False
    )
    
    # Session factory
    SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Session = scoped_session(SessionFactory)
except Exception as e:
    print(f"Failed to initialize database connection: {e}")
    engine = None
    Session = None


def init_db():
    """
    데이터베이스 연결을 확인하고 스키마를 초기화(테이블 생성)합니다.
    """
    if not engine:
        raise Exception("Database engine not initialized. Check your credentials in .env file.")
        
    try:
        # 데이터베이스 연결 확인
        with engine.connect() as conn:
            print("Successfully connected to the PostgreSQL database.")
            
        # 테이블이 존재하지 않으면 생성
        Base.metadata.create_all(bind=engine)
        print("Database schema initialized.")
    except OperationalError as e:
        print(f"Error connecting to database. Please ensure PostgreSQL is running and credentials are correct.")
        print(f"Detail: {e}")
        raise


def get_db_session():
    """
    DB 세션 컨텍스트 제너레이터 (for FastAPI/Streamlit injection if needed)
    """
    session = Session()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

if __name__ == "__main__":
    init_db()
