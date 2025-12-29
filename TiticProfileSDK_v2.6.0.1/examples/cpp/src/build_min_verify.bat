@echo off
set SDK_ROOT=D:\code\zq\dianyun\TiticProfileSDK_v2.6.0.1
set SRC=D:\code\zq\dianyun\TiticProfileSDK_v2.6.0.1\examples\cpp\src\min_verify.cpp
set OUT=D:\code\zq\dianyun\TiticProfileSDK_v2.6.0.1\examples\cpp\src\min_verify.exe
set BIN_DIR=%SDK_ROOT%\bin
set LIB_DIR=%SDK_ROOT%\lib
set INC_DIR=%SDK_ROOT%\include

echo Compiling %SRC%...
cl /EHsc /I"%INC_DIR%" "%SRC%" /link /LIBPATH:"%LIB_DIR%" titic-profilometer_sdk.lib /OUT:"%OUT%"

if %ERRORLEVEL% EQU 0 (
    echo Compilation successful! Output: %OUT%
    echo Copying DLL to output directory...
    copy "%BIN_DIR%\titic-profilometer_sdk.dll" "D:\code\zq\dianyun\TiticProfileSDK_v2.6.0.1\examples\cpp\src\"
) else (
    echo Compilation failed.
)
pause
