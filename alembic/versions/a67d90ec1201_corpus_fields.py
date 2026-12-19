"""Add corpus metadata and retrieval fields used by the application."""
from alembic import op

revision = "a67d90ec1201"
down_revision = "33ceb054c136"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE questions
          ADD COLUMN IF NOT EXISTS record_id varchar,
          ADD COLUMN IF NOT EXISTS tier varchar,
          ADD COLUMN IF NOT EXISTS needs_review boolean DEFAULT false,
          ADD COLUMN IF NOT EXISTS raw_payload jsonb,
          ADD COLUMN IF NOT EXISTS subject_id integer REFERENCES subjects(id),
          ADD COLUMN IF NOT EXISTS chapter_id integer REFERENCES chapters(id),
          ADD COLUMN IF NOT EXISTS embedding real[],
          ADD COLUMN IF NOT EXISTS tsv_content tsvector
    """)
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_questions_record_id ON questions(record_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_questions_tsv ON questions USING gin(tsv_content)")
    op.execute("""CREATE OR REPLACE TRIGGER update_question_search_text
        BEFORE INSERT OR UPDATE OF question_text ON questions FOR EACH ROW
        EXECUTE FUNCTION tsvector_update_trigger(tsv_content, 'pg_catalog.english', question_text)""")
    op.execute("UPDATE questions SET question_text=question_text WHERE tsv_content IS NULL")


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS update_question_search_text ON questions")
    for column in ("tsv_content", "embedding", "chapter_id", "subject_id", "raw_payload",
                   "needs_review", "tier", "record_id"):
        op.drop_column("questions", column)
