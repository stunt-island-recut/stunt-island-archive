// SIResFile.cpp: implementation of the SIResFile class.
//
//////////////////////////////////////////////////////////////////////

#include "stdafx.h"
#include "Test.h"
#include "SIResFile.h"
#include "SIResNames.h"

#ifdef _DEBUG
#undef THIS_FILE
static char THIS_FILE[]=__FILE__;
#define new DEBUG_NEW
#endif

//////////////////////////////////////////////////////////////////////
// Construction/Destruction
//////////////////////////////////////////////////////////////////////
static char *SIResFindName(int id)
{
	for(int i=0;i<sizeof(res_desc)/sizeof(SIRES_DESC);i++)
		{
		if(res_desc[i].id==id)
			return(res_desc[i].name);
		}
	return(NULL);
}

SIResFile::SIResFile()
{
	idBase=0;
	items=NULL;
	numItems=0;
}

SIResFile::~SIResFile()
{
	if(items)
		delete items;
	items=NULL;
}

bool SIResFile::load(char *name)
{
ulong *offsets;
char *names=NULL;

	if(!resBuffer.load(name))
		return(FALSE);

	if(resBuffer.data[0]!='R' || resBuffer.data[1]!='S')	//Signature.
		return(FALSE);

	idBase=resBuffer.data[2]<<8;	//id range

	numItems=resBuffer.data[3];	//number of items.

		//if the base id is less that 0xf00 it means its a scenery resfile.
		//scenery res dont include item names.
	if(idBase>0xf00)
		{
		ulong namesOff=*((ulong*)&resBuffer.data[4]);
		names=(char*)&resBuffer.data[namesOff];
		sprintf(resName,"%s",names);
		names+=strlen(names)+1;	//move to next name.
		offsets=(ulong*)&resBuffer.data[8];
		numItems--;	//names are the first item.
		}
	else
		{
	idBase=idBase+1;
		offsets=(ulong*)&resBuffer.data[4];
		}


	items = new SIRES_ITEM[numItems];

	int i;
char *n;
	for(i=0;i<numItems;i++)
		{
		items[i].type=0;	//unimplimented
		items[i].id=idBase+i;
		items[i].offset=offsets[i];
		if(names)
			{
			n=SIResFindName(items[i].id);
//			sprintf(items[i].name,"%s",n);
			sprintf(items[i].name,"%s",names);
			names+=strlen(names)+1;	//move to next name.
			}
		else
			{
			n=SIResFindName(items[i].id);
			if(n)
				sprintf(items[i].name,"%s",n);
			else
				sprintf(items[i].name,"<No Name>");
			}
		}
	return(TRUE);

}

void SIResFile::unload()
{

}


bool SIResFile::parseItem(int id)
{
extern int siobjParse(Buffer &buf);
	
	for(int i=0;i<numItems;i++)
		{
		if(items[i].id==id)
			{
			resBuffer.pos=items[i].offset;
			if(siobjParse(resBuffer))
				return(TRUE);
			}
		}
	return(FALSE);
}
