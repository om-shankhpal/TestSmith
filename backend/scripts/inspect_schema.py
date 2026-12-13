
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers

import app.models
from app.db.base import Base


def inspect_schema():
    # Verify that SQLAlchemy can configure all model relationships.
    configure_mappers()

    dialect = postgresql.dialect()

    print("\n=== TESTSMITH DATABASE SCHEMA ===")

    for table_name in sorted(Base.metadata.tables):
        table = Base.metadata.tables[table_name]

        print(f"\nTABLE: {table_name}")
        print("-" * 60)

        print("COLUMNS:")
        for column in table.columns:
            column_type = column.type.compile(dialect=dialect)

            print(
                f"  {column.name}: {column_type}"
                f" | nullable={column.nullable}"
                f" | primary_key={column.primary_key}"
            )

        print("\nFOREIGN KEYS:")
        if table.foreign_keys:
            for foreign_key in sorted(
                table.foreign_keys,
                key=lambda item: item.parent.name,
            ):
                print(
                    f"  {foreign_key.parent.name}"
                    f" -> {foreign_key.target_fullname}"
                    f" | ondelete={foreign_key.ondelete}"
                )
        else:
            print("  None")

        print("\nINDEXES:")
        if table.indexes:
            for index in sorted(table.indexes, key=lambda item: item.name):
                columns = ", ".join(
                    column.name for column in index.columns
                )
                print(f"  {index.name}: ({columns})")
        else:
            print("  None")

        print("\nCHECK CONSTRAINTS:")
        constraints = [
            constraint
            for constraint in table.constraints
            if constraint.__class__.__name__ == "CheckConstraint"
        ]

        if constraints:
            for constraint in constraints:
                print(f"  {constraint.name}: {constraint.sqltext}")
        else:
            print("  None")

        print("\nRELATIONSHIPS:")
        mapper = next(
            mapper
            for mapper in Base.registry.mappers
            if mapper.local_table.name == table_name
        )

        for relationship in mapper.relationships:
            print(
                f"  {relationship.key}"
                f" -> {relationship.mapper.local_table.name}"
                f" | cascade={relationship.cascade}"
            )

    print("\n=== SCHEMA INSPECTION COMPLETED ===")
    print(f"Total tables: {len(Base.metadata.tables)}")


if __name__ == "__main__":
    inspect_schema()
