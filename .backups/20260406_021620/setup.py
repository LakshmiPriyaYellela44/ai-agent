from setuptools import setup, find_packages

setup(
    name='my_project',
    version='1.0.0',
    packages=find_packages(),
    entry_points={
        'console_scripts': [
            'myapp = src.main:main',
        ],
    },
    install_requires=[
        'python-dotenv>=1.0.0',
        'pytest>=7.0.0',
        'click>=8.1.0',
        'pydantic>=2.0.0'
    ],
    extras_require={
        'dev': [
            'pytest-cov',
        ]
    }
)