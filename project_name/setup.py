from setuptools import setup, find_packages

setup(
    name='project_name',
    version='0.1.0',
    packages=find_packages(where='src'),
    package_dir={'': 'src'},
    install_requires=[
        'python-dotenv>=1.0.0',
        'pytest>=7.0.0',
        'click>=8.1.0',
        'pydantic>=2.0.0'
    ],
    entry_points={
        'console_scripts': [
            'project_name=project_name.cli:main',
        ],
    },
)