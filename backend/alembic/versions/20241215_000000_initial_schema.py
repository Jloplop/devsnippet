"""Initial schema migration."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20241215_000000"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "vector"')  # for embeddings
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')  # for fuzzy search

    # ──────────────────────────────────────────────
    # Users table
    # ──────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=True),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("bio", sa.Text, nullable=True),
        sa.Column("website", sa.String(255), nullable=True),
        sa.Column("location", sa.String(100), nullable=True),
        sa.Column("github_username", sa.String(50), nullable=True),
        sa.Column("twitter_username", sa.String(50), nullable=True),
        sa.Column("role", sa.Enum("user", "admin", "moderator", name="user_role", native_enum=False), nullable=False, server_default="user"),
        sa.Column("status", sa.Enum("active", "inactive", "suspended", "pending_verification", name="user_status", native_enum=False), nullable=False, server_default="pending_verification"),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_superuser", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("failed_login_attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferences", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_status", "users", ["status"])
    op.create_index("ix_users_created_at", "users", ["created_at"])

    # ──────────────────────────────────────────────
    # Snippets table
    # ────────----------------------------
    op.create_table(
        "snippets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("code", sa.Text, nullable=False),
        sa.Column("language", sa.Enum(
            "python", "javascript", "typescript", "html", "css", "scss", "json", "yaml",
            "markdown", "sql", "shell", "bash", "powershell", "dockerfile", "rust", "go",
            "java", "kotlin", "csharp", "cpp", "c", "php", "ruby", "swift", "lua",
            "vue", "svelte", "astro", "r", "julia", "other",
            name="snippet_language", native_enum=False
        ), nullable=False, server_default="other"),
        sa.Column("visibility", sa.Enum("private", "unlisted", "public", name="snippet_visibility", native_enum=False), nullable=False, server_default="private"),
        sa.Column("is_pinned", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("embedding", sa.ARRAY(sa.Float), nullable=True),  # Will be vector(384) after pgvector
        sa.Column("search_vector", sa.Text, nullable=True),
        sa.Column("view_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("copy_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("fork_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("like_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("current_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_snippets_owner_id", "snippets", ["owner_id"])
    op.create_index("ix_snippets_visibility", "snippets", ["visibility"])
    op.create_index("ix_snippets_language", "snippets", ["language"])
    op.create_index("ix_snippets_created_at", "snippets", ["created_at"])
    op.create_index("ix_snippets_updated_at", "snippets", ["updated_at"])
    op.create_index("ix_snippets_is_deleted", "snippets", ["is_deleted"])
    op.create_unique_constraint("uq_snippet_owner_slug", "snippets", ["owner_id", "slug"])

    # ────────----------------------------
    # Snippet Versions table
    # ────────----------------------------
    op.create_table(
        "snippet_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("code", sa.Text, nullable=False),
        sa.Column("language", sa.Enum(
            "python", "javascript", "typescript", "html", "css", "scss", "json", "yaml",
            "markdown", "sql", "shell", "bash", "powershell", "dockerfile", "rust", "go",
            "java", "kotlin", "csharp", "cpp", "c", "php", "ruby", "swift", "lua",
            "vue", "svelte", "astro", "r", "julia", "other",
            name="snippet_language", native_enum=False
        ), nullable=False),
        sa.Column("change_summary", sa.String(500), nullable=True),
        sa.Column("changed_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_snippet_versions_snippet_id", "snippet_versions", ["snippet_id"])
    op.create_index("ix_snippet_versions_version_number", "snippet_versions", ["version_number"])
    op.create_unique_constraint("uq_snippet_version_number", "snippet_versions", ["snippet_id", "version_number"])

    # ────────----------------------------
    # Tags table
    # ────────----------------------------
    op.create_table(
        "tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("slug", sa.String(50), nullable=False),
        sa.Column("description", sa.String(200), nullable=True),
        sa.Column("color", sa.String(7), nullable=False, server_default="#6366f1"),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("usage_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_tags_name", "tags", ["name"], unique=True)
    op.create_index("ix_tags_owner_id", "tags", ["owner_id"])
    op.create_index("ix_tags_is_system", "tags", ["is_system"])
    op.create_unique_constraint("uq_tag_owner_name", "tags", ["owner_id", "name"])

    # ────────----------------------------
    # Snippet-Tags association table
    # ────────----------------------------
    op.create_table(
        "snippet_tags",
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_snippet_tags_snippet_id", "snippet_tags", ["snippet_id"])
    op.create_index("ix_snippet_tags_tag_id", "snippet_tags", ["tag_id"])

    # ────────----------------------------
    # Collections table
    # ────────----------------------------
    op.create_table(
        "collections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("collections.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column("color", sa.String(7), nullable=False, server_default="#6366f1"),
        sa.Column("visibility", sa.Enum("private", "unlisted", "public", name="collection_visibility", native_enum=False), nullable=False, server_default="private"),
        sa.Column("is_pinned", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("snippet_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_collections_owner_id", "collections", ["owner_id"])
    op.create_index("ix_collections_visibility", "collections", ["visibility"])
    op.create_index("ix_collections_parent_id", "collections", ["parent_id"])
    op.create_index("ix_collections_created_at", "collections", ["created_at"])
    op.create_unique_constraint("uq_collection_owner_slug", "collections", ["owner_id", "slug"])

    # ────────----------------------------
    # Collection-Snippets association table
    # ────────----------------------------
    op.create_table(
        "collection_snippets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("collections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False, server_default="0"),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_collection_snippets_collection_id", "collection_snippets", ["collection_id"])
    op.create_index("ix_collection_snippets_snippet_id", "collection_snippets", ["snippet_id"])
    op.create_index("ix_collection_snippets_position", "collection_snippets", ["position"])
    op.create_unique_constraint("uq_collection_snippet", "collection_snippets", ["collection_id", "snippet_id"])

    # ────────----------------------------
    # Collaborations table
    # ────────----------------------------
    op.create_table(
        "collaborations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.Enum("owner", "editor", "viewer", name="collaboration_role", native_enum=False), nullable=False, server_default="viewer"),
        sa.Column("status", sa.Enum("active", "paused", "ended", name="collaboration_status", native_enum=False), nullable=False, server_default="active"),
        sa.Column("cursor_position", sa.JSON, nullable=True),
        sa.Column("selection", sa.JSON, nullable=True),
        sa.Column("color", sa.String(7), nullable=False),
        sa.Column("can_edit", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("can_comment", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("can_invite", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_collaborations_snippet_id", "collaborations", ["snippet_id"])
    op.create_index("ix_collaborations_user_id", "collaborations", ["user_id"])
    op.create_index("ix_collaborations_status", "collaborations", ["status"])
    op.create_unique_constraint("uq_collaboration_snippet_user", "collaborations", ["snippet_id", "user_id"])

    # ────────----------------------------
    # Collaboration Invites table
    # ────────----------------------------
    op.create_table(
        "collaboration_invites",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inviter_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invitee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("invitee_email", sa.String(255), nullable=True),
        sa.Column("role", sa.Enum("owner", "editor", "viewer", name="collaboration_role", native_enum=False), nullable=False, server_default="editor"),
        sa.Column("token", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.Enum("pending", "accepted", "declined", "expired", "revoked", name="invite_status", native_enum=False), nullable=False, server_default="pending"),
        sa.Column("message", sa.Text, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_collab_invites_snippet_id", "collaboration_invites", ["snippet_id"])
    op.create_index("ix_collab_invites_invitee_id", "collaboration_invites", ["invitee_id"])
    op.create_index("ix_collab_invites_status", "collaboration_invites", ["status"])

    # ────────----------------------------
    # Comments table
    # ────────----------------------------
    op.create_table(
        "comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("snippet_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("snippets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("comments.id", ondelete="CASCADE"), nullable=True),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("line_start", sa.Integer, nullable=True),
        sa.Column("line_end", sa.Integer, nullable=True),
        sa.Column("is_resolved", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("resolved_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_comments_snippet_id", "comments", ["snippet_id"])
    op.create_index("ix_comments_user_id", "comments", ["user_id"])
    op.create_index("ix_comments_parent_id", "comments", ["parent_id"])
    op.create_index("ix_comments_created_at", "comments", ["created_at"])

    # ────────----------------------------
    # Triggers for updated_at
    # ────────----------------------------
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    """)

    for table in ["users", "snippets", "tags", "collections", "comments"]:
        op.execute(f"""
            CREATE TRIGGER update_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
        """)


def downgrade() -> None:
    # Drop triggers
    for table in ["comments", "collections", "tags", "snippets", "users"]:
        op.execute(f"DROP TRIGGER IF EXISTS update_{table}_updated_at ON {table}")

    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")

    # Drop tables in reverse order
    op.drop_table("comments")
    op.drop_table("collaboration_invites")
    op.drop_table("collaborations")
    op.drop_table("collection_snippets")
    op.drop_table("collections")
    op.drop_table("snippet_tags")
    op.drop_table("tags")
    op.drop_table("snippet_versions")
    op.drop_table("snippets")
    op.drop_table("users")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS invite_status")
    op.execute("DROP TYPE IF EXISTS collaboration_status")
    op.execute("DROP TYPE IF EXISTS collaboration_role")
    op.execute("DROP TYPE IF EXISTS collection_visibility")
    op.execute("DROP TYPE IF EXISTS snippet_visibility")
    op.execute("DROP TYPE IF EXISTS snippet_language")
    op.execute("DROP TYPE IF EXISTS user_status")
    op.execute("DROP TYPE IF EXISTS user_role")