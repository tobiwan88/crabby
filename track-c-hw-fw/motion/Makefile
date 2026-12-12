.PHONY: test clean
test: test_motion test_face
	./test_face
	./test_motion $$(python3 -c 'import json; d=json.load(open("../../config/crabby.json"))["leg"]; print(d["coxa"],d["femur"],d["tibia"],d["sole_radius"])')

test_motion: test_motion.c motion.c motion.h
	$(CC) -std=c11 -Wall -Wextra -Werror $(CFLAGS) motion.c test_motion.c -lm -o $@
clean:
	rm -f test_motion test_face

test_face: test_face.c face.c face.h
	$(CC) -std=c11 -Wall -Wextra -Werror $(CFLAGS) face.c test_face.c -o $@
