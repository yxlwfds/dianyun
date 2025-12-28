// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic

#include <SdkExport.h>
#include <stdio.h>

int main(int argc, char* argv[]) {


	char ipAddress[1024] = "127.0.0.1";
	if (argc >= 2) {
		strcpy(ipAddress, argv[1]);
	}

	printf("init client with ip address:%s\n", ipAddress);
	// 初始化
	{
		ECallRetCode retResult = init_soft_control_and_data_rec_client(ipAddress, UINT8_TO_REAL_DATA);
		if (retResult != RET_ERR_SUCCESS) {
			printf("init_soft_control_and_data_rec_client failed, error code :\t%d\n", retResult);
			return -1;
		}

	}

	// 等待客户端链接上服务器
	{

		uint8_t watiSecond = 5;
		uint8_t connected = 0;
		ECallRetCode retResult = wait_client_connect_server(watiSecond, &connected);
		if (retResult != RET_ERR_SUCCESS) {
			printf("wait_client_connect_server failed, error code :\t%d\n", retResult);
			return -1;
		}
		printf("connected result :%d\n", (int)connected);

	}

	// 读取轮廓数据
	{

		char* buf = NULL;
		size_t bufSize = 0;
		ECallRetCode retResult = try_get_profile_data(4 * 1000 * 1000, &buf, &bufSize);
		if (retResult != RET_ERR_SUCCESS) {
			printf("try_get_profile_data failed, error code :\t%d\n", retResult);
			return -1;
		}
		printf("try_get_profile_data result :%d\n", retResult);

	}


	// 反初始化
	{
		ECallRetCode retResult = un_init_soft_control_and_data_rec_client();
		if (retResult != RET_ERR_SUCCESS) {
			printf("un_init_soft_control_and_data_rec_client failed, error code :\t%d\n", retResult);
			return -1;
		}
	}


}