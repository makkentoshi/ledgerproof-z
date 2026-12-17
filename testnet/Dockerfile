FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY zkool_graphql /usr/local/bin/zkool_graphql
RUN chmod +x /usr/local/bin/zkool_graphql
