CC ?= gcc
CFLAGS ?= -O3 -std=c99 -Wall -Wextra -Werror
LDFLAGS ?= -lm
PREFIX ?= $(HOME)/.local/lib

.PHONY: all shared test clean

all: shared

shared:
	mkdir -p $(PREFIX)
	$(CC) $(CFLAGS) -fPIC -shared zoe_edge.c $(LDFLAGS) -o $(PREFIX)/libzoe_edge.so

test:
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror test_zoe_edge.c zoe_edge.c $(LDFLAGS) -o /tmp/test_zoe_edge
	/tmp/test_zoe_edge
	rm -f /tmp/test_zoe_edge

clean:
	rm -f /tmp/test_zoe_edge $(PREFIX)/libzoe_edge.so
