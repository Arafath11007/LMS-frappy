#!/bin/bash

# Frappe LMS Deployment Script
# This script deploys the Frappe LMS application using Docker Compose

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default values
PROJECT="learning_prod_setup"
EMAIL="admin@yopmail.com"
IMAGE="ghcr.io/frappe/lms"
VERSION="develop"
APP="lms"
SITENAME="theunfinished.space"
HTTP_PORT="8081"
HTTPS_PORT="8443"
NO_SSL="--no-ssl"  # Use --no-ssl for easier local access

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -p, --project PROJECT    Project name (default: learning_prod_setup)"
    echo "  -e, --email EMAIL        Email for SSL (default: admin@yopmail.com)"
    echo "  -i, --image IMAGE        Docker image (default: ghcr.io/frappe/lms)"
    echo "  -v, --version VERSION    Version/tag (default: develop)"
    echo "  -a, --app APP            App to install (default: lms)"
    echo "  -s, --sitename SITE      Site name (default: theunfinished.space)"
    echo "  -h, --http-port PORT     HTTP port (default: 8081)"
    echo "  --https-port PORT        HTTPS port (default: 8443)"
    echo "  --ssl                    Enable SSL/HTTPS (default: disabled)"
    echo "  --help                   Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Deploy with defaults"
    echo "  $0 --sitename mysite.com --http-port 8080"
    echo "  $0 --ssl --http-port 8080 --https-port 8443"
    echo ""
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -p|--project)
            PROJECT="$2"
            shift 2
            ;;
        -e|--email)
            EMAIL="$2"
            shift 2
            ;;
        -i|--image)
            IMAGE="$2"
            shift 2
            ;;
        -v|--version)
            VERSION="$2"
            shift 2
            ;;
        -a|--app)
            APP="$2"
            shift 2
            ;;
        -s|--sitename)
            SITENAME="$2"
            shift 2
            ;;
        -h|--http-port)
            HTTP_PORT="$2"
            shift 2
            ;;
        --https-port)
            HTTPS_PORT="$2"
            shift 2
            ;;
        --ssl)
            NO_SSL=""
            shift
            ;;
        --help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

print_status "Starting Frappe LMS deployment..."
print_status "Project: $PROJECT"
print_status "Site: $SITENAME"
print_status "HTTP Port: $HTTP_PORT"
print_status "HTTPS Port: $HTTPS_PORT"
print_status "SSL: $([ -z "$NO_SSL" ] && echo "Enabled" || echo "Disabled")"

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    print_error "Docker is not running. Please start Docker and try again."
    exit 1
fi

print_status "Docker is running"

# Check if easy-install.py exists
if [ ! -f "easy-install.py" ]; then
    print_error "easy-install.py not found in current directory"
    exit 1
fi

# Check if frappe_docker directory exists
if [ ! -d "frappe_docker" ]; then
    print_warning "frappe_docker directory not found. It will be cloned by the script."
fi

# Build the command
CMD="python3 easy-install.py deploy"
CMD="$CMD --project=$PROJECT"
CMD="$CMD --email=$EMAIL"
CMD="$CMD --image=$IMAGE"
CMD="$CMD --version=$VERSION"
CMD="$CMD --app=$APP"
CMD="$CMD --sitename=$SITENAME"
CMD="$CMD --http-port=$HTTP_PORT"
CMD="$CMD --https-port=$HTTPS_PORT"

# Add SSL flag if not disabled
if [ -n "$NO_SSL" ]; then
    CMD="$CMD $NO_SSL"
fi

# Add confirm-site-mismatch flag
CMD="$CMD --confirm-site-mismatch"

print_status "Executing: $CMD"
echo ""

# Run the deployment
if eval $CMD; then
    print_status "Deployment completed successfully!"
    echo ""
    print_status "Access your site at:"
    if [ -z "$NO_SSL" ]; then
        echo "  HTTPS: https://$SITENAME:$HTTPS_PORT"
        echo "  HTTP:  http://$SITENAME:$HTTP_PORT"
    else
        echo "  HTTP:  http://$SITENAME:$HTTP_PORT"
    fi
    echo ""
    print_status "Admin password saved in: $SCRIPT_DIR/${PROJECT}-passwords.txt"
    echo ""
else
    print_error "Deployment failed!"
    exit 1
fi