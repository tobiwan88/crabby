.PHONY: test clean
FLAGS = -std=c11 -Wall -Wextra -Werror $(CFLAGS)
test: test_persona test_link
	./test_persona
	./test_link
test_persona: test_persona.c persona.c chirp.c persona.h chirp.h acts.h
	$(CC) $(FLAGS) test_persona.c persona.c chirp.c -lm -o $@
test_link: test_link.c link.c link.h acts.h
	$(CC) $(FLAGS) test_link.c link.c -o $@
clean:
	rm -f test_persona test_link
