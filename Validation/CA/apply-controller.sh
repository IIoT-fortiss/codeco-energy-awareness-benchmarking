# SPDX-FileCopyrightText: 2023 fortiss GmbH
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileContributor: Dalal Ali, fortiss

# chmod -R 777 .
# ./apply-controller.sh

# apply all deployments
kubectl apply -f ca_controller/ca-crd.yaml
kubectl apply -f ca_controller/ca-role.yaml
kubectl apply -f ca_controller/ca-role-binding.yaml
kubectl apply -f ca_controller/ca-controller-deployment.yaml
