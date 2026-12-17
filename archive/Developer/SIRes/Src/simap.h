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

typedef struct{
	int x,y,z;
	}SIPOINT;

typedef struct{
	int type;
	int x,y,z;
	unsigned int next;	 //index
	}POS_TYPE;

typedef struct{
	int type;
	int x,z;
	unsigned int next;  //index
	}POSXZ_TYPE;

typedef struct{
	int type;
	int obj;
	int ext;
	int splitdist;
	unsigned int next;  //index
	}NODE1_TYPE;

typedef struct{
	int type;
	unsigned int ptr;  //index
	unsigned int next;  //index
	}NODE2_TYPE;


typedef struct{
	int type;
	unsigned int ptr;  //index
	unsigned int next;  //index
	int sortvalue;  //??
	}XPLANE_TYPE;


typedef struct{
	int type;
	unsigned int ptr;  //index
	unsigned int next;  //index
	int sortvalue;  //??
	}ZPLANE_TYPE;

typedef struct{
	int type;
	unsigned int ptr;	 //index
	unsigned int next;	 //index
	int slope;	
	int coord;	
	}HSLOPE_TYPE;


typedef struct{
	int type;
	unsigned int ptr;	 //index
	unsigned int next;	 //index
	int slope;	
	int coord;	
	}VSLOPE_TYPE;


typedef struct{
	int type;
	int	obj;
	}LEAF_TYPE;

typedef struct{
	int type;
	unsigned int next;	 //index
	//poly here.    lgl_poly	dw	?
	}GLEAF_TYPE;

typedef struct{
	int type;
	int splitdist;
	int ext;
	int x,y,z;
	unsigned int ptr;  //index
	unsigned int next; //index
	//poly here.    lgr_poly	dw	?
	}GROUND_TYPE;



int simapLoad(char *name);
void simapRender();

#endif /* simap_h */



