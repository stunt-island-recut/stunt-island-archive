// simap.h

#ifndef simap_h
#define simap_h

#define 	SP_POS		0
#define 	SP_1NODE		2
#define 	SP_2NODE		4
#define 	SP_XPLANE	6
#define 	SP_ZPLANE	8
#define 	SP_LEAF		10
#define 	SP_GROUND	12
#define 	SP_GLEAF		14
#define 	SP_HSLOPE	16
#define 	SP_VSLOPE	18
#define 	SP_LIST		20
#define 	SP_POSXZ		22

int simap_load(char *name);
void simap_render();

#endif /* simap_h */



