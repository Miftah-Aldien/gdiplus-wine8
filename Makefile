CC=i686-w64-mingw32-gcc
CFLAGS=-O2 -Iinclude -Isrc -D__WINESRC__ -DWINE_NO_DEBUG_MSGS
SRC=$(wildcard src/*.c)
OBJ=$(SRC:.c=.o)
TARGET=gdiplus.dll

all: $(TARGET)

$(TARGET): $(OBJ)
	$(CC) -shared -o $@ $(OBJ) gdiplus.def -lgdi32 -luser32 -lole32

clean:
	rm -f src/*.o $(TARGET)
