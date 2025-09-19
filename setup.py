from setuptools import setup, find_packages

setup(
    name="notioneer",
    version="0.1.0",
    description="Notioneer - A schema-driven bridge between LLMs and Notion",
    author="Henry Huick",
    url="https://github.com/lepremiere/notioneer",
    packages=find_packages(include=["notioneer", "notioneer.*"]),
    install_requires=[
        "requests>=2.31.0",
    ],
    extras_require={
        "dev": [
            "pytest>=8.0.0",
            "black>=24.0.0",
            "flake8>=6.1.0",
        ]
    },
    python_requires=">=3.9",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
)
