optasm /Dfile=%1 makesh,tmpshp;
tlink /x tmpshp
exe2bin tmpshp
split tmpshp.bin %1.bin 2
del tmpshp.*

