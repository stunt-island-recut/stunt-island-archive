// File MyGraph.cpp

#include "stdafx.h"
#include "oglctrl.h" 
#include "MyGraph.h"


CMyGraph::CMyGraph()
         :RotationX(-70),RotationY(30),cameraDist(2.0f)
{
	objDlist=0;
}

BEGIN_MESSAGE_MAP(CMyGraph,COpenGLCtrls)
    ON_WM_LBUTTONDOWN()
    ON_WM_LBUTTONUP()
    ON_WM_RBUTTONDOWN()
    ON_WM_RBUTTONUP()
    ON_WM_MOUSEMOVE()
END_MESSAGE_MAP()

extern GLint Gen3DObjectList();

void CMyGraph::OnCreateRC()
{
    glClearColor(0.2f,0.2f,0.2f,0.0f);
//    glClearDepth(1.0f);
   
	GLfloat ls=1.0;
    GLfloat glfLightAmbient[] = { 0.1f*ls, 0.1f*ls, 0.1f*ls, 1.0f };
    GLfloat glfLightDiffuse[] = { 0.9f*ls, 0.9f*ls, 0.9f*ls, 1.0f };
    GLfloat glfLightSpecular[] = { 0.9f*ls, 0.9f*ls, 0.9f*ls, 1.0f };

    //
    // Add a light to the scene.
    //

    glLightfv (GL_LIGHT0, GL_AMBIENT, glfLightAmbient);
    glLightfv (GL_LIGHT0, GL_DIFFUSE, glfLightDiffuse);
    glLightfv (GL_LIGHT0, GL_SPECULAR, glfLightSpecular);
//    glEnable (GL_LIGHTING);
    glEnable (GL_LIGHT0);

    //
    // Enable depth testing and backface culling.
    //
//	glDepthRange(0.0,10);
 
    glEnable (GL_DEPTH_TEST);
    glEnable (GL_CULL_FACE);

	lightsEnabled=TRUE;	//Logo is lit.
	objDlist=Gen3DObjectList();

	extern int simapLoad(char *name);
	simapLoad(NULL);


}

static GLint genGrid(int steps)
{
float x,y;
GLint list;

//	list=glGenLists(1);
//	glNewList(list, GL_COMPILE);
    glBegin(GL_LINES);
	glColor3f(1.0f,1.0f,1.0f);
    for( x=-1.0f;x<1.0f;x+=(1.0f/steps) )
	    for( y=-1.0f;y<1.0f;y+=(1.0f/steps) )
			{
			glVertex3f(-1.0f,y,-0.1f);
			glVertex3f( 1.0f,y,-0.1f);
			glVertex3f(x,-1.0,-0.1f);
			glVertex3f(x, 1.0,-0.1f);
			}
    glEnd();
//	glEndList();

return(NULL);

	return(list);
}

void CMyGraph::OnRender()
{
static GLint gridDlist=0;


    // Rotate the model

//	glClear (GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

	glMatrixMode (GL_MODELVIEW);
	glLoadIdentity ();
//	glRotatef (30.0f, 1.0f, 0.0f, 0.0f);
    gluLookAt(0,0,cameraDist,0.0,0,0,0,1,0);
    glRotatef((GLfloat)RotationX,1.0f,0.0f,0.0f);
    glRotatef((GLfloat)RotationY,0.0f,0.0f,1.0f);
//	glScalef (100.0f,100.0f,100.0f);

	if(!gridDlist)
		gridDlist=genGrid(11);

//	glTranslatef (0.0f, 0.0f, -0.2f);

//	glPolygonMode(GL_FRONT,GL_LINE);
//	glPolygonMode(GL_BACK,GL_LINE);
	if(gridDlist)
		{
		glCallList(gridDlist);
		}

	glTranslatef (0.0f, 0.0f, 0.001f);

//glDisable (GL_LIGHTING);

		//turn lights on?
	if(lightsEnabled)
		glEnable (GL_LIGHTING);

	extern void simapRender();
	simapRender();

	if(objDlist)
		glCallList(objDlist);

	glDisable (GL_LIGHTING);

    // Show a sphere (if it works...)
    // This call will cause a memory leak on termination
//    glColor3f(1.0f,0.0f,0.0f);
//    auxWireSphere(1);


}

void CMyGraph::OnDestroyRC()
{
    TRACE0("The memory leak is caused by the call to auxWireSphere\n");
}

void CMyGraph::OnViewport(int cx, int cy)
{
    glViewport(0,0,cx,cy);
}

void CMyGraph::OnViewing()
{
//    gluLookAt(0,-2,cameraDist,0,0,0,0,1,0);
}

void CMyGraph::OnProjection(GLdouble AspectRatio)
{
    gluPerspective(30,AspectRatio,0.1,100);
}

void CMyGraph::OnLButtonDown(UINT nFlags, CPoint point)
{
    SetCapture();
    MouseDown=point;
    SetCursor(LoadCursor(NULL,IDC_SIZEALL));
}

void CMyGraph::OnLButtonUp(UINT nFlags, CPoint point)
{
    ReleaseCapture();
}
void CMyGraph::OnRButtonDown(UINT nFlags, CPoint point)
{
    SetCapture();
    MouseDown=point;
    SetCursor(LoadCursor(NULL,IDC_SIZEALL));
}

void CMyGraph::OnRButtonUp(UINT nFlags, CPoint point)
{
    ReleaseCapture();
}

void CMyGraph::OnMouseMove(UINT nFlags, CPoint point)
{
    CRect R;
    GetClientRect(&R);

    if (!GetCapture() || R.IsRectEmpty()) 
        return;

	if(nFlags&MK_LBUTTON)
		{
	    // Implement wild rotation 
	    RotationY=(RotationY+((point.x-MouseDown.x)*360/R.Width()))%360; 
	    RotationX=(RotationX+((point.y-MouseDown.y)*360/R.Height())); 

		if(RotationX<-180)
			RotationX=-180;
		if(RotationX>0)
			RotationX=0;
		}

	if(nFlags&MK_RBUTTON)
		{
	    cameraDist=(cameraDist+((point.y-MouseDown.y)*10.0f/R.Height())); 

		if(cameraDist>20.0f)
			cameraDist=20.0f;
		if(cameraDist<0.0f)
			cameraDist=0.0f;
//		OnViewing();
		}

    MouseDown=point;
    InvalidateRect(NULL);
}
    

void CMyGraph::setDlist(int dlist)
{
	if(!dlist)
		return;

//	if(objDlist)
//		glDeleteLists(objDlist,1);

	objDlist=dlist;
	InvalidateRect(NULL);
}

int CMyGraph::startNewDlist()
{
int list;
	
//	if(objDlist)
//		glDeleteLists(objDlist,1);
COpenGLCtrls::BeginOpenGLDrawing();


	list=glGenLists(1);

	if(!list)
		GetOpenGLError();

	glNewList(list, GL_COMPILE);
	return(list);
}

void CMyGraph::endDlist()
{
	glEndList();
COpenGLCtrls::EndOpenGLDrawing();
}
