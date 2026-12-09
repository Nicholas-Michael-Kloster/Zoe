CC ?= gcc
CFLAGS ?= -O3 -std=c99 -Wall -Wextra -Werror
SAN_FLAGS ?= -fsanitize=address,undefined
LDFLAGS ?= -lm
PREFIX ?= $(HOME)/.local/lib

.PHONY: all shared test clean

all: shared

shared:
	mkdir -p $(PREFIX)
	$(CC) $(CFLAGS) -fPIC -shared zoe_edge_core.c $(LDFLAGS) -o $(PREFIX)/libzoe_edge.so

test:
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) test_zoe_edge.c zoe_edge.c $(LDFLAGS) -o /tmp/test_zoe_edge
	/tmp/test_zoe_edge
	rm -f /tmp/test_zoe_edge
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) test_zoe_edge_core.c zoe_edge_core.c $(LDFLAGS) -o /tmp/test_zoe_edge_core
	/tmp/test_zoe_edge_core
	rm -f /tmp/test_zoe_edge_core

clean:
	rm -f /tmp/test_zoe_edge /tmp/test_zoe_edge_core $(PREFIX)/libzoe_edge.so
