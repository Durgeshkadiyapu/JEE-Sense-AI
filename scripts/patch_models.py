with open(r'D:\jee-sense-ai\app\db\models.py', 'r', encoding='utf-8') as f:
    text = f.read()

target = '''    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id"),
        nullable=True,
        index=True,
    )'''

replacement = target + '''

    subject_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("subjects.id"),
        nullable=True,
        index=True,
    )

    chapter_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("chapters.id"),
        nullable=True,
        index=True,
    )'''

if target in text:
    text = text.replace(target, replacement)
    print("Replaced topic_id with subject_id and chapter_id successfully!")
else:
    print("Target not found in models.py")

with open(r'D:\jee-sense-ai\app\db\models.py', 'w', encoding='utf-8', newline='\r\n') as f:
    f.write(text)
