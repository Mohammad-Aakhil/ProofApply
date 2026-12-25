"""Tool and skill names the claim checker looks for in a bullet.

If a bullet names one of these, the cited work item must name it too.
The job's own skills and the profile's skills are added at check time.
"""
KNOWN_TECH = [
    "Python", "Java", "Golang", "Rust", "C++", "C#", "JavaScript", "TypeScript", "Ruby", "PHP", "Scala", "Kotlin",
    "FastAPI", "Django", "Flask", "Spring Boot", "Node.js", "React", "Vue", "Angular", "Next.js",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Cassandra", "DynamoDB", "SQLite", "Elasticsearch", "Snowflake",
    "Kafka", "RabbitMQ", "Celery", "Airflow", "Spark", "Hadoop", "dbt", "Pandas", "NumPy",
    "Docker", "Kubernetes", "Terraform", "Ansible", "Helm", "Jenkins", "GitHub Actions", "GitLab CI",
    "AWS", "GCP", "Azure", "Lambda", "ECS", "EKS", "S3",
    "GraphQL", "gRPC", "PyTorch", "TensorFlow", "CUDA", "LangChain", "LangGraph", "RAG",
    "Prometheus", "Grafana", "Datadog", "Linux", "pytest",
]

# Common short or alternate names, mapped to the name used in profiles.
ALIASES = {"postgres": "postgresql", "k8s": "kubernetes", "js": "javascript", "ts": "typescript"}
