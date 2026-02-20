# Dockerfile for Bus Ticketer Service
# Pure in-memory storage - No database required
# Uses Tomcat to serve the WAR file

FROM tomcat:10-jdk21

# Set working directory
WORKDIR /usr/local/tomcat

# Copy the built WAR file to webapps with /bus-ticket-service context path
COPY server/target/bus-ticketer-service-1.0.0.war /usr/local/tomcat/webapps/bus-ticket-service.war

# Update Tomcat server.xml to listen on port 9090
RUN sed -i 's/port="8080"/port="9090"/g' /usr/local/tomcat/conf/server.xml

# Expose port
EXPOSE 9090

# Environment variables
ENV CATALINA_OPTS="-Xms256m -Xmx512m -XX:+UseStringDeduplication"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:9090/bus-ticket-service/health || exit 1

# Start Tomcat
CMD ["catalina.sh", "run"]
