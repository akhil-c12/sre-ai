from neo4j import GraphDatabase
import logging
from pathlib import Path
from typing import Optional
from .config_manager import ConfigManager

logger = logging.getLogger(__name__)

class DataGraph():
    def __init__(self, uri: Optional[str] = None, username: Optional[str] = None, pw: Optional[str] = None) -> None:
        # Use ConfigManager if parameters not provided
        if not all([uri, username, pw]):
            config_manager = ConfigManager()
            config = config_manager.config
            uri = uri or config.neo4j_uri
            username = username or config.neo4j_user
            pw = pw or config.neo4j_password
        
        if not uri or not username or not pw:
            raise ValueError("Neo4j URI, username, and password must be configured")
        
        self.driver = GraphDatabase.driver(uri=uri, auth=(username, pw))
        self.services = self.get_services()

    def close(self):
        """Close the Neo4j driver when one was created."""
        if self.driver is not None:
            self.driver.close()
        logger.info("neo4j driver closed")
        
    def query(self, query, parameters=None, db=None):
        """Query neo4j database"""
        try:
            session = self.driver.session(database=db) if db is not None else self.driver.session()
            with session:
                result = session.run(query, parameters)
                return [record.data() for record in result]
        except Exception as e:
            raise RuntimeError("DataGraph query failed") from e
    
    def drop_datagraph(self, confirmation: Optional[bool] = None):
        """Drop all nodes and relationships in the database after confirmation.

        Args:
            confirmation (Optional[bool]): If True, skip prompt and drop data. If False, skip drop. If None, prompt user.
        """
        if confirmation is None:
            user_input = input("Are you sure you want to drop all data in the database? Type 'yes' to confirm: ")
            confirmed = user_input.lower() == 'yes'
        else:
            confirmed = confirmation

        if confirmed:
            self.query("MATCH (n) DETACH DELETE n")
            logger.info("All data has been dropped from the database.")
            return True
        else:
            logger.info("Operation canceled.")
            return False

    def create_datagraph(self, file_path: str):
        """Create the datagraph by executing queries from a file."""
        path = Path(file_path)
        queries = path.read_text(encoding="utf-8")

        # Remove line comments before splitting the graph's semicolon-delimited Cypher statements.
        uncommented = "\n".join(line.split("//", 1)[0] for line in queries.splitlines())
        query_count = 0
        for query in uncommented.split(";"):
            query = query.strip()
            if query:
                self.query(query)
                query_count += 1
        logger.info("DataGraph created successfully. Executed %d queries.", query_count)
        return query_count

    def get_services(self) -> list:
        """Return all the kubernetes services in the cluster"""
        result = self.query("MATCH (s:Service) RETURN s.name")
        services = [record["s.name"] for record in result] if result else []
        return services
    
    def get_services_used_by(self, service: str) -> str | list:
        """Return all the services that are used by the given service to complete its tasks"""
        if service not in self.services:
            return f"The service {service} doesn't exist in the cluster."
        query = "MATCH (s:Service {name: $service_name})-[:CALLS]->(c:Service) RETURN c.name"
        params = {"service_name": service}
        result = self.query(query, params)
        services_used = [record["c.name"] for record in result] if result else []
        return services_used
    
    def get_dependencies(self, service: str) -> str | dict:
        """Retrieves all dependencies for a specified service from kubernetes cluster."""
        if service not in self.services:
            return f"The service {service} doesn't exist in the cluster."
        query = """
        MATCH (s:Service {name: $service_name})-[:USES]->(dependency)
        RETURN dependency.name AS dependencyName, labels(dependency)[0] AS dependencyType
        """
        params = {"service_name": service}
        result = self.query(query, params)

        if result and len(result) > 0:
            return {record["dependencyName"]: record["dependencyType"] for record in result}
        else:
            return f"The service {service} has no dependencies"
    
    def get_service_summary(self, service: str) -> str:
        """
        Generates a summary of a given service, including the services it calls and its dependencies (for LLM purposes).
        """
        if service not in self.services:
            return f"The service {service} doesn't exist in the cluster."
        services_used = self.get_services_used_by(service)
        dependencies = self.get_dependencies(service)

        summary = f"The service {service} "
        if len(services_used) > 0:
            summary += f"uses {len(services_used)} services to complete its tasks: {', '.join(services_used)}."
        else:
            summary += f"doesn't use any other services to complete its tasks."

        if isinstance(dependencies, dict) and len(dependencies) > 0:
            summary += f" It has the following {len(dependencies.keys())} dependencies: " + ", ".join([f"{name} ({dep_type})" for name, dep_type in dependencies.items()]) + "."

        return summary
