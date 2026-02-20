#!/usr/bin/env python3
"""
Bus Ticketer - Automated Build, Deploy & Run Script
Handles: Clean build server → Deploy with Docker → Clean build client → Run client
"""

import os
import sys
import subprocess
import time
from pathlib import Path
from typing import Optional, Tuple

# Color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(title: str):
    """Print a formatted header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}{Colors.ENDC}\n")

def print_success(message: str):
    """Print success message"""
    print(f"{Colors.OKGREEN}✓ {message}{Colors.ENDC}")

def print_error(message: str):
    """Print error message"""
    print(f"{Colors.FAIL}✗ {message}{Colors.ENDC}")

def print_info(message: str):
    """Print info message"""
    print(f"{Colors.OKCYAN}ℹ {message}{Colors.ENDC}")

def print_warning(message: str):
    """Print warning message"""
    print(f"{Colors.WARNING}⚠ {message}{Colors.ENDC}")

def run_command(command: list, description: str, cwd: Optional[str] = None) -> Tuple[bool, str]:
    """
    Run a shell command and return success status and output

    Args:
        command: List of command parts
        description: Description of what command does
        cwd: Optional working directory

    Returns:
        Tuple of (success, output)
    """
    print_info(description)
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode == 0:
            print_success(description)
            return True, result.stdout
        else:
            print_error(f"{description} - Exit code: {result.returncode}")
            if result.stderr:
                print(f"{Colors.FAIL}Error output:{Colors.ENDC}\n{result.stderr}")
            return False, result.stderr
    except subprocess.TimeoutExpired:
        print_error(f"{description} - Command timed out (5 minutes)")
        return False, "Command timeout"
    except Exception as e:
        print_error(f"{description} - {str(e)}")
        return False, str(e)

def check_prerequisites() -> bool:
    """Check if required tools are available"""
    print_header("Checking Prerequisites")

    tools_required = {
        'java': ['-version'],
        'mvn': ['-version'],
        'docker': ['--version'],
    }

    all_ok = True
    for tool, args in tools_required.items():
        success, output = run_command([tool] + args, f"Checking {tool}")
        if success:
            # Extract version info
            version_line = output.split('\n')[0] if output else "unknown"
            print_success(f"Found {tool}: {version_line.strip()}")
        else:
            print_error(f"{tool} not found. Please install it.")
            all_ok = False

    return all_ok

def get_java_home() -> Optional[str]:
    """Get JAVA_HOME for Java 21"""
    # Try common Java 21 locations
    common_paths = [
        '/Users/swivel/Library/Java/JavaVirtualMachines/openjdk-22.0.2/Contents/Home',
        '/usr/lib/jvm/java-21-openjdk',
        '/usr/local/opt/openjdk@21',
        os.environ.get('JAVA_HOME'),
    ]

    for path in common_paths:
        if path and os.path.exists(path):
            return path

    return None

def build_server(base_dir: str, java_home: Optional[str]) -> bool:
    """Clean and build the server WAR"""
    print_header("Building Server (Maven Clean Package)")

    server_dir = os.path.join(base_dir, 'bus-ticketer-service', 'server')

    if not os.path.exists(server_dir):
        print_error(f"Server directory not found: {server_dir}")
        return False

    # Build Maven command
    env = os.environ.copy()
    if java_home:
        env['JAVA_HOME'] = java_home
        print_info(f"Using JAVA_HOME: {java_home}")

    command = ['mvn', 'clean', 'package', '-DskipTests']
    success, output = run_command(command, "Building server WAR", cwd=server_dir)

    if success:
        war_file = os.path.join(server_dir, 'target', 'bus-ticketer-service-1.0.0.war')
        if os.path.exists(war_file):
            size_mb = os.path.getsize(war_file) / (1024 * 1024)
            print_success(f"Server WAR built successfully ({size_mb:.2f} MB)")
            return True
        else:
            print_error(f"WAR file not found at {war_file}")
            return False

    return False

def deploy_with_docker(base_dir: str) -> bool:
    """Build Docker image and deploy"""
    print_header("Deploying with Docker")

    dockerfile_dir = os.path.join(base_dir, 'bus-ticketer-service')

    if not os.path.exists(os.path.join(dockerfile_dir, 'Dockerfile')):
        print_error(f"Dockerfile not found in {dockerfile_dir}")
        return False

    # Stop existing container if running
    print_info("Stopping existing bus-ticket-service container...")
    run_command(['docker', 'stop', 'bus-ticket-service'], "Stopping container")
    run_command(['docker', 'rm', 'bus-ticket-service'], "Removing container")

    # Build Docker image
    command = ['docker', 'build', '-t', 'bus-ticket-service:1.0.0', '.']
    success, output = run_command(command, "Building Docker image", cwd=dockerfile_dir)

    if not success:
        return False

    # Run Docker container
    command = [
        'docker', 'run', '-d',
        '-p', '9090:9090',
        '--name', 'bus-ticket-service',
        'bus-ticket-service:1.0.0'
    ]
    success, output = run_command(command, "Starting Docker container")

    if success:
        print_info("Waiting for service to start...")
        time.sleep(3)

        # Check health
        for attempt in range(10):
            health_cmd = [
                'curl', '-f',
                'http://localhost:9090/bus-ticket-service/health'
            ]
            health_ok, _ = run_command(health_cmd, f"Health check (attempt {attempt + 1}/10)")
            if health_ok:
                print_success("Service is healthy and running!")
                print_success(f"Server deployed on http://localhost:9090/bus-ticket-service")
                return True
            time.sleep(1)

        print_warning("Health check failed after 10 attempts, but container may still be starting")
        return True

    return False

def build_client(base_dir: str, java_home: Optional[str]) -> bool:
    """Clean and build the client JAR"""
    print_header("Building Client (Maven Clean Package)")

    client_dir = os.path.join(base_dir, 'bus-ticketer-client', 'client')

    if not os.path.exists(client_dir):
        print_error(f"Client directory not found: {client_dir}")
        return False

    env = os.environ.copy()
    if java_home:
        env['JAVA_HOME'] = java_home

    command = ['mvn', 'clean', 'package', '-DskipTests']
    success, output = run_command(command, "Building client JAR", cwd=client_dir)

    if success:
        jar_file = os.path.join(client_dir, 'target', 'bus-ticketer-client-1.0.0.jar')
        if os.path.exists(jar_file):
            size_kb = os.path.getsize(jar_file) / 1024
            print_success(f"Client JAR built successfully ({size_kb:.2f} KB)")
            return True
        else:
            print_error(f"JAR file not found at {jar_file}")
            return False

    return False

def run_client(base_dir: str, java_home: Optional[str]) -> bool:
    """Run the client application"""
    print_header("Running Client Application")

    jar_file = os.path.join(base_dir, 'bus-ticketer-client', 'client', 'target', 'bus-ticketer-client-1.0.0.jar')

    if not os.path.exists(jar_file):
        print_error(f"Client JAR not found at {jar_file}")
        return False

    env = os.environ.copy()
    if java_home:
        env['JAVA_HOME'] = java_home

    print_info("Starting client (interactive mode)")
    print_info("Use default server: http://localhost:9090")
    print_info("Press Ctrl+C to exit\n")

    try:
        command = ['java', '-jar', jar_file]
        subprocess.run(command, cwd=base_dir, env=env)
        return True
    except KeyboardInterrupt:
        print_info("\nClient stopped by user")
        return True
    except Exception as e:
        print_error(f"Error running client: {str(e)}")
        return False

def main():
    """Main execution flow"""
    print(f"{Colors.BOLD}{Colors.HEADER}")
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║         Bus Ticketer - Automated Build, Deploy & Run Script        ║")
    print("║                     Java 21 LTS | Tomcat 10                        ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print(f"{Colors.ENDC}\n")

    # Get base directory
    base_dir = os.path.dirname(os.path.abspath(__file__))
    print_info(f"Working directory: {base_dir}")

    # Check prerequisites
    if not check_prerequisites():
        print_error("Prerequisites check failed. Please install required tools.")
        return 1

    # Get Java home
    java_home = get_java_home()
    if java_home:
        print_success(f"Using Java from: {java_home}")
    else:
        print_warning("Could not find Java 21, will use system default")

    # Build server
    if not build_server(base_dir, java_home):
        print_error("Server build failed")
        return 1

    # Deploy with Docker
    if not deploy_with_docker(base_dir):
        print_error("Docker deployment failed")
        return 1

    # Build client
    if not build_client(base_dir, java_home):
        print_error("Client build failed")
        return 1

    # Run client
    print_header("Summary")
    print_success("All build tasks completed successfully!")
    print_info("Service endpoints:")
    print_info("  Health: http://localhost:9090/bus-ticket-service/health")
    print_info("  Availability: http://localhost:9090/bus-ticket-service/api/v1/reservation/availability")
    print_info("  Book: http://localhost:9090/bus-ticket-service/api/v1/reservation/book")

    # Ask to run client
    print("\n" + "="*70)
    response = input(f"{Colors.BOLD}Start client application? (y/n): {Colors.ENDC}").strip().lower()

    if response == 'y':
        run_client(base_dir, java_home)
    else:
        print_info("Client not started. You can run it manually with:")
        jar_path = os.path.join(base_dir, 'bus-ticketer-client', 'client', 'target', 'bus-ticketer-client-1.0.0.jar')
        print_info(f"  java -jar {jar_path}")

    return 0

if __name__ == '__main__':
    sys.exit(main())
