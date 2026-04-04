from sqlalchemy import Column, Integer, String, Text, JSON, DateTime
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import hashlib

Base = declarative_base()


class CodeChunk(Base):
    __tablename__ = "code_chunks"

    id = Column(Integer, primary_key=True)
    repo = Column(String)
    file_path = Column(String)
    content = Column(Text)
    embedding = Column(JSON)
    content_hash = Column(String)
    indexed_at = Column(DateTime, default=datetime.utcnow)

    @staticmethod
    def generate_hash(content):
        return hashlib.sha256(content.encode()).hexdigest()


class WorkflowSession(Base):
    __tablename__ = "workflow_sessions"

    id = Column(String, primary_key=True)
    ticket = Column(Text)
    repo = Column(String)
    patch = Column(Text)
    status = Column(String)
    pr_url = Column(String)
