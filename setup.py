from setuptools import find_packages, setup

setup(
    name="oncoskills",
    version="2026.4.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    include_package_data=True,
    package_data={"oncoskills": ["bayes_priors_2026q4.json", "skills/*/*.md", "skills/*/*.py"]},
    entry_points={
        "console_scripts": [
            "oncoskills=oncoskills.cli:main",
            "oncoguard=oncoguard.cli:main",
        ]
    },
)
